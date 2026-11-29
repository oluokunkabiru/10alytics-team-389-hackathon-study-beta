"""Apply saved models to new data without retraining (used by the dashboard).

Produces the same scored tables as `src.models.train`: topic predictions,
readiness scores and question quality.
"""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import pandas as pd

from src import config
from src.features.build import as_of_week
from src.models import difficulty as diff
from src.models import readiness as rd
from src.models import weak_topic as wt


def score(
    attempts: pd.DataFrame,
    question_stats: pd.DataFrame,
    topics: pd.DataFrame,
    questions: pd.DataFrame,
    model_dir: Path = config.MODEL_DIR,
    threshold: float = config.READINESS_THRESHOLD,
) -> dict[str, pd.DataFrame]:
    week_now = as_of_week(attempts, topics)

    # Difficulty and quality describe this data, so they are refitted on it.
    b, ability = diff.fit_rasch(attempts)
    quality = diff.question_quality(attempts, question_stats, b, ability)

    # The weak-topic model was trained with the saved difficulty scale.
    saved_b = pd.Series(json.loads((model_dir / "question_difficulty.json").read_text())["difficulty"])
    saved_b = saved_b.reindex(questions["question_id"]).fillna(b).fillna(0.0)
    bundle = joblib.load(model_dir / "weak_topic.joblib")
    current = wt.current_features(attempts, topics, saved_b, questions, week_now)
    topic_predictions = wt.rank_topics(bundle["model"], current)

    readiness = rd.Readiness.from_json(json.loads((model_dir / "readiness.json").read_text()))
    scores = readiness.explain(rd.snapshot(attempts, topics, week_now))
    scores["at_risk"] = scores["p_pass"] < threshold

    return {
        "topic_predictions": topic_predictions,
        "readiness_scores": scores,
        "question_quality": quality,
    }


def main() -> None:
    """Score processed data with the saved models (no retraining).

        python -m src.models.score --data data/processed/
    """
    import argparse

    from src.pipeline import load

    ap = argparse.ArgumentParser(description="Score processed data with the saved models.")
    ap.add_argument("--data", type=Path, default=config.ROOT / "data/processed")
    ap.add_argument("--models", type=Path, default=config.MODEL_DIR)
    args = ap.parse_args()
    topics = load.load_topics()
    questions = load.load_question_meta()
    attempts = load.read_clean_attempts(args.data / "attempts_clean.csv")
    stats = pd.read_csv(args.data / "question_stats.csv")
    for name, df in score(attempts, stats, topics, questions, args.models).items():
        df.to_csv(args.data / f"{name}.csv", index=False)
        print(f"{name}: {len(df):,} rows")


if __name__ == "__main__":
    main()
