"""Impact calculator (README Section 9).

    python -m src.impact.report --data data/processed/ --out docs/impact-report.json

Every figure is a plain formula over the processed data and the values in
`assumptions.yaml`, and the report includes the formula and the assumptions
behind each number.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pandas as pd
import yaml

from src import config

DEFAULT_ASSUMPTIONS = config.ROOT / os.getenv("IMPACT_ASSUMPTIONS", "src/impact/assumptions.yaml")


def load_assumptions(path: Path = DEFAULT_ASSUMPTIONS) -> dict:
    return yaml.safe_load(path.read_text())


def _v(assumptions: dict, key: str) -> float:
    return float(assumptions[key]["value"])


def bank_mb() -> float:
    """Size of the weekly topic banks actually shared to each student."""
    return sum(p.stat().st_size for p in config.BANKS_DIR.glob("*.json")) / 1e6


def compute(attempts: pd.DataFrame, class_week: pd.DataFrame, assumptions: dict) -> dict:
    students = attempts["student_id"].nunique()
    schools = attempts["school_id"].nunique()
    answered = len(attempts)

    sheets = answered / _v(assumptions, "questions_per_printed_page")
    co2 = sheets * _v(assumptions, "kg_co2_per_sheet")
    tests = class_week.loc[class_week["students_practised"] > 0,
                           ["school_id", "subject_id", "week"]].drop_duplicates().shape[0]
    teacher_hours = tests * _v(assumptions, "hours_per_weekly_test")
    shared_mb = students * bank_mb()
    data_mb = max(0.0, students * _v(assumptions, "full_bank_mb_per_student") - shared_mb)
    naira = sheets * _v(assumptions, "naira_per_page") + data_mb * _v(assumptions, "naira_per_mb")

    taught = class_week[class_week["taught"]]
    threshold = _v(assumptions, "reteach_accuracy_threshold")
    flagged = taught[(taught["students_on_time"] > 0) & (taught["accuracy"] < threshold)]

    gain = learning_gain(attempts)

    metrics = {
        "paper_saved_sheets": {
            "value": round(sheets), "formula": "questions answered ÷ questions per printed page",
            "inputs": {"questions_answered": answered},
            "assumptions": ["questions_per_printed_page"]},
        "co2_avoided_kg": {
            "value": round(co2, 1), "formula": "sheets saved × kg CO2e per sheet",
            "assumptions": ["kg_co2_per_sheet"]},
        "teacher_hours_saved": {
            "value": round(teacher_hours, 1),
            "formula": "weekly topic tests delivered by the app × hours to write, print and mark one by hand",
            "inputs": {"weekly_tests": tests}, "assumptions": ["hours_per_weekly_test"]},
        "data_saved_mb": {
            "value": round(data_mb), "formula": "(students × full bank size) − students × size of weekly topic banks shared",
            "inputs": {"students": students, "weekly_banks_mb_per_student": round(bank_mb(), 3)},
            "assumptions": ["full_bank_mb_per_student"]},
        "money_saved_ngn": {
            "value": round(naira), "formula": "sheets × ₦ per page + MB saved × ₦ per MB",
            "assumptions": ["naira_per_page", "naira_per_mb"]},
        "gaps_caught_early": {
            "value": int(len(flagged)),
            "formula": "class-topic pairs practised in the week taught where class accuracy is below the reteach threshold",
            "inputs": {"class_topics_taught": int(len(taught))},
            "assumptions": ["reteach_accuracy_threshold"]},
        "learning_gain": {
            "value": gain["gain"], "formula": "mean accuracy on revision sessions − mean accuracy on the first session, same student and topic",
            "inputs": gain, "assumptions": [],
            "caveat": "Students mostly revisit topics they did badly on, so part of this rise is regression to the mean. A pilot with a comparison group would measure the true gain."},
    }
    per_student = {k: metrics[k]["value"] / students for k in
                   ["paper_saved_sheets", "co2_avoided_kg", "data_saved_mb", "money_saved_ngn"]}
    per_student["teacher_hours_saved"] = metrics["teacher_hours_saved"]["value"] / students

    scale = {
        name: {"students": n, **{k: round(v * n) if k != "co2_avoided_kg" else round(v * n, 1)
                                 for k, v in per_student.items()}}
        for name, n in assumptions["scale_students"].items()
    }
    return {
        "observed": {"students": students, "schools": schools, "questions_answered": answered},
        "metrics": metrics,
        "per_student": {k: round(v, 4) for k, v in per_student.items()},
        "projected": scale,
        "assumptions": assumptions,
        "note": "Assumption values are placeholders until sourced; see src/impact/assumptions.yaml.",
    }


def learning_gain(attempts: pd.DataFrame) -> dict:
    s = (attempts.groupby(["student_id", "topic_id", "session_id"])
         .agg(acc=("is_correct", "mean"), start=("answered_at", "min")).reset_index()
         .sort_values("start"))
    s["n"] = s.groupby(["student_id", "topic_id"]).cumcount()
    first = s[s["n"] == 0].set_index(["student_id", "topic_id"])["acc"]
    later = s[s["n"] > 0].groupby(["student_id", "topic_id"])["acc"].mean()
    both = pd.concat([first.rename("first"), later.rename("later")], axis=1, join="inner")
    if both.empty:
        return {"gain": None, "student_topics_revisited": 0}
    return {
        "gain": round(float((both["later"] - both["first"]).mean()), 4),
        "first_session_accuracy": round(float(both["first"].mean()), 4),
        "revision_accuracy": round(float(both["later"].mean()), 4),
        "student_topics_revisited": int(len(both)),
    }


def main() -> None:
    from src.pipeline import load

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", type=Path, default=config.ROOT / "data/processed")
    ap.add_argument("--out", type=Path, default=config.ROOT / "docs/impact-report.json")
    ap.add_argument("--assumptions", type=Path, default=DEFAULT_ASSUMPTIONS)
    args = ap.parse_args()

    attempts = load.read_clean_attempts(args.data / "attempts_clean.csv")
    class_week = pd.read_csv(args.data / "class_week.csv")
    report = compute(attempts, class_week, load_assumptions(args.assumptions))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    for k, m in report["metrics"].items():
        print(f"{k:22} {m['value']}")


if __name__ == "__main__":
    main()
