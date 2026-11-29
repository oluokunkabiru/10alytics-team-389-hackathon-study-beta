import json
import math

import numpy as np
import pandas as pd
import pytest

from src.models import readiness as rd
from src.models import weak_topic as wt
from src.models.difficulty import fit_rasch
from src.models.train import train_all
from src.pipeline import load
from src.pipeline.run import run
from src.synthetic.generate import generate


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    root = tmp_path_factory.mktemp("models")
    attempts, outcomes, truth = generate(n_students=500, seed=11, n_schools=5, noise=0.01)
    attempts.to_csv(root / "attempts.csv", index=False)
    outcomes.to_csv(root / "outcomes.csv", index=False)
    (root / "truth.json").write_text(json.dumps(truth))
    run(root / "attempts.csv", root / "processed")
    metrics = train_all(root / "processed", root / "models", root / "outcomes.csv", root / "truth.json", seed=1)
    return root, metrics


def test_weak_topic_beats_app_rule(trained):
    m = trained[1]["weak_topic"]
    assert m["auc"] > m["baseline_auc_app_rule"]
    assert m["auc"] > 0.65


def test_readiness_is_useful_and_calibrated(trained):
    m = trained[1]["readiness"]
    assert m["auc"] > 0.75
    assert m["brier"] < m["baseline_brier_base_rate"]


def test_planted_faulty_questions_are_flagged(trained):
    rec = trained[1]["synthetic_recovery"]
    assert rec["faulty_questions_found"] == "2/2"
    assert rec["false_flags"] == []


def test_readiness_json_formula_matches_python(trained):
    """The Flutter app will evaluate the JSON formula; it must agree with Python."""
    root, _ = trained
    spec = json.loads((root / "models" / "readiness.json").read_text())
    scores = pd.read_csv(root / "processed" / "readiness_scores.csv").head(50)
    for _, row in scores.iterrows():
        z = sum(c * (row[f] - m) / s for f, c, m, s in
                zip(spec["features"], spec["coef"], spec["mean"], spec["scale"]))
        p = 1 / (1 + math.exp(-(spec["intercept"] + z)))
        assert p == pytest.approx(row["p_pass"], abs=1e-4)
    model = rd.Readiness.from_json(spec)
    assert model.predict(scores) == pytest.approx(scores["p_pass"].to_numpy(), abs=1e-4)


def test_readiness_reasons_only_lower_scores(trained):
    scores = pd.read_csv(trained[0] / "processed" / "readiness_scores.csv")
    effects = scores[["reason_1_effect", "reason_2_effect", "reason_3_effect"]].to_numpy()
    assert (effects <= 0).all()
    shown = scores["reason_1"].fillna("") != ""
    assert (scores.loc[shown, "reason_1_effect"] < -rd.MIN_REASON_EFFECT).all()
    assert set(scores.loc[shown, "reason_1"]) <= set(rd.LABELS.values())


def test_topic_predictions_rank_every_taught_topic(trained):
    preds = pd.read_csv(trained[0] / "processed" / "topic_predictions.csv")
    per_student = preds.groupby("student_id")
    assert (per_student.size() == 30).all()
    assert (per_student["revisit_rank"].min() == 1).all()
    assert preds["p_correct"].between(0, 1).all()


def test_history_features_use_only_earlier_answers():
    a = pd.DataFrame({
        "attempt_id": ["1", "2", "3"], "student_id": ["s"] * 3, "topic_id": ["T"] * 3,
        "subject_id": ["BIO"] * 3, "question_id": ["q1", "q2", "q3"], "week": [1] * 3,
        "activity_week": [1, 1, 3], "is_correct": [True, False, True],
        "answered_at": pd.to_datetime(["2026-09-15T10:00Z", "2026-09-15T10:01Z", "2026-09-29T10:00Z"]),
    })
    f = wt.history_features(a, pd.Series({"q1": 0.0, "q2": 1.0, "q3": -1.0}))
    assert f["topic_answered"].tolist() == [0, 1, 2]
    assert f["topic_mastery"].tolist() == pytest.approx([0.5, 2 / 3, 0.5])
    assert f["weeks_since_practised"].isna().tolist() == [True, False, False]
    assert f["weeks_since_practised"].iloc[2] == 2


def test_rasch_recovers_known_difficulties():
    rng = np.random.default_rng(0)
    true_b = {"q_easy": -1.5, "q_mid": 0.0, "q_hard": 1.5}
    rows = []
    for s in range(400):
        theta = rng.normal()
        for q, b in true_b.items():
            rows.append({"student_id": f"s{s}", "question_id": q, "skipped": False,
                         "is_correct": rng.random() < 1 / (1 + np.exp(-(theta - b)))})
    b, _ = fit_rasch(pd.DataFrame(rows))
    assert b["q_easy"] < b["q_mid"] < b["q_hard"]
    assert b["q_hard"] - b["q_easy"] == pytest.approx(3.0, abs=0.6)


def test_clean_loader_restores_types(trained):
    a = load.read_clean_attempts(trained[0] / "processed" / "attempts_clean.csv")
    assert a["is_correct"].dtype == bool
    assert str(a["answered_at"].dt.tz) == "UTC"
