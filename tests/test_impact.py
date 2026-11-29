import pandas as pd
import pytest

from src.impact import report


def _attempts():
    t = pd.Timestamp("2026-09-15T10:00Z")
    rows = []
    # Student s1: first session on T 1/3 correct, a later revision 3/3.
    for i, (sess, ok) in enumerate([("a", 1), ("a", 0), ("a", 0), ("b", 1), ("b", 1), ("b", 1)]):
        rows.append({"student_id": "s1", "school_id": "X", "topic_id": "T", "session_id": sess,
                     "is_correct": bool(ok), "answered_at": t + pd.Timedelta(days=7 * (sess == "b"), minutes=i)})
    # Student s2: one session only (no revision).
    for i in range(4):
        rows.append({"student_id": "s2", "school_id": "X", "topic_id": "T", "session_id": "c",
                     "is_correct": True, "answered_at": t + pd.Timedelta(minutes=i)})
    return pd.DataFrame(rows)


def _assumptions(**over):
    base = {k: {"value": v} for k, v in {
        "questions_per_printed_page": 5, "kg_co2_per_sheet": 0.01, "hours_per_weekly_test": 2,
        "full_bank_mb_per_student": 10, "naira_per_page": 20, "naira_per_mb": 1.0,
        "reteach_accuracy_threshold": 0.5}.items()}
    base.update(over)
    base["scale_students"] = {"one_school": 100}
    return base


def _class_week():
    return pd.DataFrame({
        "school_id": ["X", "X", "X"], "subject_id": ["BIO"] * 3, "week": [1, 2, 3],
        "students_practised": [2, 2, 0], "students_on_time": [2, 1, 0],
        "accuracy": [0.4, 0.9, None], "taught": [True, True, False],
    })


def test_formulas(monkeypatch):
    monkeypatch.setattr(report, "bank_mb", lambda: 0.5)
    r = report.compute(_attempts(), _class_week(), _assumptions())
    m = r["metrics"]
    assert m["paper_saved_sheets"]["value"] == 2           # 10 answers / 5 per page
    assert m["co2_avoided_kg"]["value"] == pytest.approx(0.0, abs=0.05)
    assert m["teacher_hours_saved"]["value"] == 4           # 2 weekly tests x 2 h
    assert m["data_saved_mb"]["value"] == 19                # 2 x 10 - 2 x 0.5
    assert m["money_saved_ngn"]["value"] == 2 * 20 + 19     # sheets + data
    assert m["gaps_caught_early"]["value"] == 1             # week 1 accuracy 0.4 < 0.5
    assert r["projected"]["one_school"]["paper_saved_sheets"] == 100  # 1 sheet per student


def test_learning_gain_compares_first_session_with_revision():
    g = report.learning_gain(_attempts())
    assert g["student_topics_revisited"] == 1
    assert g["first_session_accuracy"] == pytest.approx(1 / 3, abs=1e-4)
    assert g["gain"] == pytest.approx(2 / 3, abs=1e-4)


def test_assumptions_file_has_every_key():
    a = report.load_assumptions()
    for key in ["questions_per_printed_page", "kg_co2_per_sheet", "hours_per_weekly_test",
                "full_bank_mb_per_student", "naira_per_page", "naira_per_mb", "reteach_accuracy_threshold"]:
        assert a[key]["value"] > 0 and "source" in a[key]
    assert set(a["scale_students"]) == {"one_school", "one_state", "national"}
