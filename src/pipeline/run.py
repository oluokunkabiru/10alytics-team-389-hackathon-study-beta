"""Validate, clean and build features from an attempts export.

    python -m src.pipeline.run --input data/synthetic/attempts.csv --out data/processed/

Writes `attempts_clean.csv`, the four feature tables from `src.features.build`
and `validation_report.json` into the output directory.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from src import config
from src.features.build import as_of_week, build_all
from src.pipeline import load
from src.pipeline.validate import clean_attempts, enrich


def run(input_path: Path, out_dir: Path) -> dict:
    topics = load.load_topics()
    questions = load.load_question_meta()
    raw = load.read_attempts(input_path)

    clean, report = clean_attempts(raw, questions, topics)
    attempts = enrich(clean, questions, topics)
    tables = build_all(attempts, topics, questions)

    out_dir.mkdir(parents=True, exist_ok=True)
    attempts.to_csv(out_dir / "attempts_clean.csv", index=False)
    for name, df in tables.items():
        df.to_csv(out_dir / f"{name}.csv", index=False)

    report.update({
        "input": str(input_path),
        "as_of_week": as_of_week(attempts, topics),
        "students": int(attempts["student_id"].nunique()),
        "schools": int(attempts["school_id"].nunique()),
        "tables": {name: len(df) for name, df in tables.items()},
    })
    (out_dir / "validation_report.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", type=Path, default=config.DATA_PATH)
    ap.add_argument("--out", type=Path, default=config.ROOT / "data/processed")
    args = ap.parse_args()
    report = run(args.input, args.out)
    dropped = {k: v for k, v in report["dropped"].items() if v}
    print(f"{report['rows_in']:,} rows in, {report['rows_out']:,} kept; dropped: {dropped or 'none'}")
    print(f"fixed: {report['fixed']}; as of week {report['as_of_week']}; tables: {report['tables']}")


if __name__ == "__main__":
    main()
