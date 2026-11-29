"""Data loading for the dashboard: the synthetic sample or an uploaded export.

Uploaded files are processed in memory and never written to disk
(README Section 13).
"""

from __future__ import annotations

import io
import json
from dataclasses import dataclass

import pandas as pd
import streamlit as st

from src import config
from src.features.build import as_of_week, build_all
from src.models.score import score
from src.pipeline import load
from src.pipeline.validate import clean_attempts, enrich

PROCESSED = config.ROOT / "data" / "processed"
SAMPLE = config.ROOT / "data" / "synthetic" / "attempts.csv"
TABLES = ["student_topic", "student_subject", "class_week", "question_stats",
          "topic_predictions", "readiness_scores", "question_quality"]


@dataclass
class Dataset:
    label: str
    attempts: pd.DataFrame
    tables: dict[str, pd.DataFrame]
    report: dict
    week_now: int


@st.cache_data(show_spinner=False)
def curriculum() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    return load.load_topics(), load.load_objectives(), load.load_question_banks()


def _process(raw: pd.DataFrame, label: str) -> Dataset:
    topics, _, banks = curriculum()
    questions = banks[load.QUESTION_META]
    clean, report = clean_attempts(raw, questions, topics)
    if clean.empty:
        raise ValueError("No valid rows left after cleaning.")
    attempts = enrich(clean, questions, topics)
    tables = build_all(attempts, topics, questions)
    tables.update(score(attempts, tables["question_stats"], topics, questions))
    return Dataset(label, attempts, tables, report, as_of_week(attempts, topics))


@st.cache_data(show_spinner="Loading the synthetic sample…")
def sample() -> Dataset:
    """Uses the processed sample if it is on disk; otherwise rebuilds it from
    the seeded generator (about 30 seconds, e.g. on a fresh deployment)."""
    if all((PROCESSED / f"{t}.csv").exists() for t in TABLES) and (PROCESSED / "attempts_clean.csv").exists():
        topics = load.load_topics()
        attempts = load.read_clean_attempts(PROCESSED / "attempts_clean.csv")
        tables = {t: pd.read_csv(PROCESSED / f"{t}.csv") for t in TABLES}
        report = json.loads((PROCESSED / "validation_report.json").read_text())
        return Dataset("Synthetic sample (2,000 students)", attempts, tables, report, as_of_week(attempts, topics))
    if SAMPLE.exists():
        raw = load.read_attempts(SAMPLE)
    else:
        from src.synthetic.generate import generate

        attempts, _, _ = generate(n_students=2000, seed=42)
        raw = attempts.astype(str)
    return _process(raw, "Synthetic sample (2,000 students)")


@st.cache_data(show_spinner="Processing the uploaded file…", max_entries=3)
def uploaded(content: bytes, name: str) -> Dataset:
    raw = pd.read_csv(io.BytesIO(content), dtype=str, keep_default_na=False)
    return _process(raw, f"Uploaded: {name}")
