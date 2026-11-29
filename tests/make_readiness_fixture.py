"""Writes test/fixtures/readiness_parity.json for the Flutter readiness test.

    python -m tests.make_readiness_fixture

Takes a few synthetic students' answers up to a given week, and records the
features and P(pass) that the Python model computes, so the Dart code in
lib/logic/readiness.dart can be checked against them.
"""

import json

import pandas as pd

from src import config
from src.models import readiness as rd
from src.pipeline import load

WEEK = 6
OUT = config.ROOT / "test" / "fixtures" / "readiness_parity.json"


def main() -> None:
    topics = load.load_topics()
    model = rd.Readiness.from_json(json.loads((config.MODEL_DIR / "readiness.json").read_text()))
    attempts = load.read_clean_attempts(config.ROOT / "data/processed/attempts_clean.csv")
    attempts = attempts[attempts["activity_week"] <= WEEK]
    # Two typical students plus one who has never touched Geography.
    per_subject = attempts.groupby("student_id")["subject_id"].nunique()
    picks = per_subject[per_subject == 3].index[:2].tolist() + per_subject[per_subject == 2].index[:1].tolist()

    cases = []
    for sid in picks:
        a = attempts[attempts["student_id"] == sid].sort_values("answered_at")
        snap = rd.snapshot(a, topics, WEEK)
        snap["p_pass"] = model.predict(snap)
        cases.append({
            "student_id": sid,
            "week": WEEK,
            "attempts": [
                {"topic_id": r.topic_id, "session_id": r.session_id, "mode": r.mode,
                 "is_correct": bool(r.is_correct), "skipped": bool(r.skipped), "app_week": int(r.activity_week)}
                for r in a.itertuples()
            ],
            "expected": {
                r["subject_id"]: {**{f: float(r[f]) for f in rd.FEATURES}, "p_pass": float(r["p_pass"])}
                for _, r in snap.iterrows()
            },
        })
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"cases": cases}, indent=1) + "\n")
    print(f"{len(cases)} cases -> {OUT}")


if __name__ == "__main__":
    pd.options.display.width = 200
    main()
