"""Loaders for the curriculum map, question banks and attempt logs."""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

import jsonschema
import pandas as pd

from src import config

ATTEMPT_COLUMNS = [
    "attempt_id", "student_id", "school_id", "topic_id", "question_id", "session_id",
    "mode", "is_correct", "skipped", "time_taken_s", "answered_at",
]

# Question metadata columns kept in tables; question text stays in the banks.
QUESTION_META = [
    "question_id", "topic_id", "objective_id", "source", "exam_year",
    "bloom_level", "difficulty_tag", "review_status", "generator_model",
]


@cache
def schema(name: str) -> dict:
    return json.loads((config.SCHEMA_DIR / f"{name}.schema.json").read_text())


def load_topics(path: Path | None = None) -> pd.DataFrame:
    df = pd.read_csv(path or config.CURRICULUM_DIR / "topics.csv", dtype=str)
    df["term"] = df["term"].astype(int)
    df["week"] = df["week"].astype(int)
    df["sustainability_link"] = df["sustainability_link"].str.lower().eq("true")
    return df


def load_objectives(path: Path | None = None) -> pd.DataFrame:
    return pd.read_csv(path or config.CURRICULUM_DIR / "objectives.csv", dtype=str)


def load_question_banks(directory: Path | None = None, validate: bool = True) -> pd.DataFrame:
    """All questions from every bank file, one row each, including text."""
    validator = jsonschema.Draft202012Validator(schema("question")) if validate else None
    rows = []
    for path in sorted((directory or config.BANKS_DIR).glob("*.json")):
        bank = json.loads(path.read_text())
        if validator:
            errors = sorted(validator.iter_errors(bank), key=lambda e: list(e.path))
            if errors:
                e = errors[0]
                raise ValueError(f"{path.name}: {'/'.join(map(str, e.path))}: {e.message}")
        rows.extend(bank["questions"])
    df = pd.DataFrame(rows)
    df["exam_year"] = df["exam_year"].astype("Int64")
    return df


def load_question_meta(directory: Path | None = None) -> pd.DataFrame:
    return load_question_banks(directory)[QUESTION_META]


def read_attempts(path: Path) -> pd.DataFrame:
    """Reads attempts.csv as text; `src.pipeline.validate` parses and checks types."""
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def read_clean_attempts(path: Path) -> pd.DataFrame:
    """Reads `attempts_clean.csv` written by `src.pipeline.run`, restoring types."""
    df = pd.read_csv(path, dtype={"student_id": str, "school_id": str, "question_id": str, "topic_id": str})
    for col in ["is_correct", "skipped", "sustainability_link"]:
        df[col] = df[col].astype(str).str.lower().eq("true")
    df["answered_at"] = pd.to_datetime(df["answered_at"], utc=True, format="ISO8601")
    return df
