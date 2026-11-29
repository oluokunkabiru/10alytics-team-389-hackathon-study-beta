import json

import pandas as pd
import pytest

from src.features import build
from src.pipeline import load
from src.pipeline.run import run
from src.pipeline.validate import clean_attempts, enrich
from src.synthetic.generate import generate

TOPICS = load.load_topics()
QUESTIONS = load.load_question_meta()

GOOD = {
    # Same format as lib/data/attempt_csv.dart writes.
    "attempt_id": "a1", "student_id": "STU-ABCD2345", "school_id": "SCH-XYZ",
    "topic_id": "SS2-BIO-T1-W1", "question_id": "SS2-BIO-T1-W1-Q001", "session_id": "s1",
    "mode": "weekly", "is_correct": "true", "skipped": "false", "time_taken_s": "12",
    "answered_at": "2026-09-15T14:00:00.000Z",
}


def frame(*overrides: dict) -> pd.DataFrame:
    return pd.DataFrame([{**GOOD, "attempt_id": f"a{i}", **o} for i, o in enumerate(overrides)])


def test_app_export_row_passes():
    clean, report = clean_attempts(frame({}), QUESTIONS, TOPICS)
    assert report["rows_dropped"] == 0
    row = clean.iloc[0]
    assert bool(row["is_correct"]) and not bool(row["skipped"])
    assert row["time_taken_s"] == 12
    assert row["answered_at"] == pd.Timestamp("2026-09-15T14:00:00Z")


@pytest.mark.parametrize("override, rule", [
    ({"student_id": ""}, "missing_value"),
    ({"is_correct": "maybe"}, "bad_boolean"),
    ({"is_correct": "true", "skipped": "true"}, "correct_and_skipped"),
    ({"mode": "quiz"}, "bad_mode"),
    ({"time_taken_s": "0"}, "bad_time_taken"),
    ({"time_taken_s": "abc"}, "bad_time_taken"),
    ({"answered_at": "yesterday"}, "bad_timestamp"),
    ({"answered_at": "2025-01-01T10:00:00Z"}, "outside_term"),
    ({"question_id": "NOPE"}, "unknown_question"),
    ({"topic_id": "SS2-BIO-T1-W2"}, "topic_mismatch"),
])
def test_bad_rows_are_dropped_with_reason(override, rule):
    clean, report = clean_attempts(frame({}, override), QUESTIONS, TOPICS)
    assert len(clean) == 1
    assert report["dropped"][rule] == 1
    assert sum(report["dropped"].values()) == 1


def test_duplicates_and_long_times():
    df = frame({}, {"time_taken_s": "4000"})
    df = pd.concat([df, df.iloc[[0]], df.iloc[[1]].assign(question_id="SS2-BIO-T1-W1-Q002")])
    clean, report = clean_attempts(df, QUESTIONS, TOPICS)
    assert report["dropped"]["exact_duplicate"] == 1
    assert report["dropped"]["duplicate_attempt_id"] == 1
    assert report["fixed"]["time_capped_at_600s"] == 1
    assert clean["time_taken_s"].max() == 600


def test_missing_column_is_an_error():
    with pytest.raises(ValueError, match="mode"):
        clean_attempts(frame({}).drop(columns="mode"), QUESTIONS, TOPICS)


def test_mastery_matches_app_rule():
    # Mirrors test/data_test.dart: 1 of 4 correct -> needs work; 2 answers -> not started.
    score = build.mastery_score(pd.Series([1, 2]), pd.Series([4, 2]))
    assert score.tolist() == pytest.approx([2 / 6, 3 / 4])
    assert build.mastery_level(score, pd.Series([4, 2])).tolist() == ["needs_work", "not_started"]


def test_longest_streak():
    weeks = pd.DataFrame({"student_id": ["s"] * 5, "activity_week": [1, 2, 4, 5, 6]})
    assert build._longest_streak(weeks, ["student_id"])["s"] == 3


def test_enrich_assigns_activity_week_in_lagos_time():
    # 23:30 UTC on Sunday 20 Sept is 00:30 Monday in Lagos: week 2.
    clean, _ = clean_attempts(frame({"answered_at": "2026-09-20T23:30:00Z"}), QUESTIONS, TOPICS)
    assert enrich(clean, QUESTIONS, TOPICS)["activity_week"].item() == 2


def test_end_to_end_finds_planted_faulty_questions(tmp_path):
    attempts, _, truth = generate(n_students=400, seed=3, n_schools=4, noise=0.02)
    src = tmp_path / "attempts.csv"
    attempts.to_csv(src, index=False)
    report = run(src, tmp_path / "out")

    injected = truth["injected_noise"]
    dropped = report["dropped"]
    assert dropped["exact_duplicate"] == injected["duplicate_rows"]
    assert dropped["missing_value"] == injected["missing_student_id"]
    assert dropped["unknown_question"] == injected["unknown_question"]
    assert dropped["correct_and_skipped"] == injected["correct_and_skipped"]
    assert dropped["bad_time_taken"] + report["fixed"]["time_capped_at_600s"] == injected["bad_time_taken"]

    for name in ["attempts_clean", "student_topic", "student_subject", "class_week", "question_stats"]:
        assert (tmp_path / "out" / f"{name}.csv").exists()
    assert json.loads((tmp_path / "out" / "validation_report.json").read_text())["rows_out"] > 0

    qs = pd.read_csv(tmp_path / "out" / "question_stats.csv")
    worst = set(qs.nsmallest(len(truth["faulty_questions"]), "discrimination")["question_id"])
    assert worst == set(truth["faulty_questions"])

    ss = pd.read_csv(tmp_path / "out" / "student_subject.csv")
    assert ss["coverage"].between(0, 1).all()
    risk = ss["student_id"].isin(truth["at_risk_students"])
    assert ss.loc[risk, "weekly_mastery"].mean() < ss.loc[~risk, "weekly_mastery"].mean()
