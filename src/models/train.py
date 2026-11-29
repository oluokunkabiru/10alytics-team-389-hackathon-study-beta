"""Train, evaluate and export the three models.

    python -m src.models.train --data data/processed/ --out models/

Reads the pipeline output in --data and writes:

* models/: `weak_topic.joblib`, `readiness.json` (weights for the Flutter
  app), `question_difficulty.json` and `metrics.json`;
* --data: scored tables for the dashboard: `topic_predictions.csv`,
  `readiness_scores.csv` and `question_quality.csv`.

Students are split 80/20 into train and test sets (never splitting one
student across both), and every metric is measured on the test students.
If a synthetic `ground_truth.json` is given, the metrics also report how
well the models recover the planted hard topics, faulty questions and
at-risk students.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, roc_auc_score

from src import config
from src.features.build import as_of_week
from src.models import difficulty as diff
from src.models import readiness as rd
from src.models import weak_topic as wt
from src.pipeline import load

SNAPSHOT_WEEKS = (4, 6, 8, 10)


def split_students(students: pd.Series, seed: int, test_share: float = 0.2) -> set[str]:
    ids = np.array(sorted(students.unique()))
    rng = np.random.default_rng(seed)
    return set(rng.choice(ids, int(len(ids) * test_share), replace=False))


def _auc(y, p) -> float | None:
    return round(float(roc_auc_score(y, p)), 4) if len(set(y)) == 2 else None


def train_all(data_dir: Path, out_dir: Path, outcomes_path: Path | None,
              truth_path: Path | None, seed: int = 42) -> dict:
    topics = load.load_topics()
    questions = load.load_question_meta()
    attempts = load.read_clean_attempts(data_dir / "attempts_clean.csv")
    qstats = pd.read_csv(data_dir / "question_stats.csv")
    week_now = as_of_week(attempts, topics)
    test_ids = split_students(attempts["student_id"], seed)
    is_test = attempts["student_id"].isin(test_ids)
    out_dir.mkdir(parents=True, exist_ok=True)
    metrics: dict = {
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seed": seed, "as_of_week": week_now,
        "students": {"train": int(attempts.loc[~is_test, "student_id"].nunique()),
                     "test": int(attempts.loc[is_test, "student_id"].nunique())},
    }

    # 1. Question difficulty. Fit on training students for the weak-topic
    #    features (so test answers don't leak in), then on everyone for output.
    b_train, _ = diff.fit_rasch(attempts[~is_test])
    b_all, ability = diff.fit_rasch(attempts)
    quality = diff.question_quality(attempts, qstats, b_all, ability)
    quality.to_csv(data_dir / "question_quality.csv", index=False)
    (out_dir / "question_difficulty.json").write_text(json.dumps({
        "model": "rasch_1pl",
        "difficulty": {q: round(float(v), 4) for q, v in b_all.items()},
    }, indent=1) + "\n")
    metrics["difficulty"] = {
        "questions": int(b_all.size),
        "flagged": quality.loc[quality["flagged"], "question_id"].tolist(),
        "ai_vs_exam": diff.ai_vs_exam(quality),
    }

    # 2. Weak-topic model.
    hist = wt.history_features(attempts, b_train)
    train_rows, test_rows = hist[~hist["student_id"].isin(test_ids)], hist[hist["student_id"].isin(test_ids)]
    model = wt.fit(train_rows, seed)
    p = model.predict_proba(test_rows[wt.FEATURES])[:, 1]
    metrics["weak_topic"] = {
        "auc": _auc(test_rows["y"], p),
        "baseline_auc_app_rule": _auc(test_rows["y"], test_rows["topic_mastery"]),
        "brier": round(float(brier_score_loss(test_rows["y"], p)), 4),
        "test_answers": len(test_rows),
        "feature_importance_auc_drop": wt.feature_importance(model, test_rows, seed),
    }
    final = wt.fit(wt.history_features(attempts, b_all), seed)
    joblib.dump({"model": final, "features": wt.FEATURES}, out_dir / "weak_topic.joblib")
    current = wt.current_features(attempts, topics, b_all, questions, week_now)
    ranked = wt.rank_topics(final, current)
    ranked.to_csv(data_dir / "topic_predictions.csv", index=False)

    # 3. Readiness model (needs end-of-term outcomes).
    if outcomes_path and outcomes_path.exists():
        outcomes = pd.read_csv(outcomes_path, dtype={"student_id": str})
        outcomes["passed"] = outcomes["passed"].astype(str).str.lower().eq("true")
        weeks = [w for w in SNAPSHOT_WEEKS if w <= week_now] or [week_now]
        snaps = pd.concat([rd.snapshot(attempts, topics, w) for w in weeks])
        snaps = snaps.merge(outcomes[["student_id", "subject_id", "passed"]], on=["student_id", "subject_id"])
        test = snaps["student_id"].isin(test_ids)
        model_r = rd.Readiness.fit(snaps[~test])
        pr = model_r.predict(snaps[test])
        y = snaps.loc[test, "passed"].astype(int)
        base_rate = float(snaps.loc[~test, "passed"].mean())
        metrics["readiness"] = {
            "auc": _auc(y, pr),
            "baseline_auc_mastery_only": _auc(y, snaps.loc[test, "weekly_mastery"]),
            "brier": round(float(brier_score_loss(y, pr)), 4),
            "baseline_brier_base_rate": round(float(brier_score_loss(y, np.full(len(y), base_rate))), 4),
            "auc_by_snapshot_week": {
                int(w): _auc(y[snaps.loc[test, "snapshot_week"] == w], pr[(snaps.loc[test, "snapshot_week"] == w).to_numpy()])
                for w in weeks
            },
            "coefficients": dict(zip(rd.FEATURES, model_r.coef.round(3).tolist())),
        }
        final_r = rd.Readiness.fit(snaps)
        (out_dir / "readiness.json").write_text(json.dumps(final_r.to_json(
            config.READINESS_THRESHOLD,
            {"trained_on": f"{data_dir.name} ({len(snaps):,} snapshots, weeks {weeks})",
             "trained_at": metrics["trained_at"]},
        ), indent=2) + "\n")
        scores = final_r.explain(rd.snapshot(attempts, topics, week_now))
        scores["at_risk"] = scores["p_pass"] < config.READINESS_THRESHOLD
        scores.to_csv(data_dir / "readiness_scores.csv", index=False)
    else:
        metrics["readiness"] = {"skipped": "no outcomes file"}
        scores = None

    if truth_path and truth_path.exists():
        metrics["synthetic_recovery"] = _recovery(json.loads(truth_path.read_text()), quality, ranked, scores, test_ids)

    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    return metrics


def _recovery(truth: dict, quality: pd.DataFrame, ranked: pd.DataFrame,
              scores: pd.DataFrame | None, test_ids: set[str]) -> dict:
    """How well the models find what the generator planted (synthetic data only)."""
    flagged = set(quality.loc[quality["flagged"], "question_id"])
    faulty = set(truth["faulty_questions"])
    hard = set(truth["hard_topics"])
    topic_p = ranked.groupby("topic_id")["p_correct"].mean().nsmallest(len(hard))
    out = {
        "faulty_questions_found": f"{len(flagged & faulty)}/{len(faulty)}",
        "false_flags": sorted(flagged - faulty),
        "hard_topics_in_weakest_predicted": f"{len(set(topic_p.index) & hard)}/{len(hard)}",
    }
    if scores is not None:
        s = scores[scores["student_id"].isin(test_ids)]
        per_student = s.groupby("student_id")["p_pass"].mean()
        y = per_student.index.isin(truth["at_risk_students"]).astype(int)
        out["at_risk_auc"] = _auc(y, -per_student.to_numpy())
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", type=Path, default=config.ROOT / "data/processed")
    ap.add_argument("--out", type=Path, default=config.MODEL_DIR)
    ap.add_argument("--outcomes", type=Path, default=config.ROOT / "data/synthetic/outcomes.csv")
    ap.add_argument("--truth", type=Path, default=config.ROOT / "data/synthetic/ground_truth.json")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    m = train_all(args.data, args.out, args.outcomes, args.truth, args.seed)
    print(json.dumps({k: v for k, v in m.items() if k != "trained_at"}, indent=2))


if __name__ == "__main__":
    main()
