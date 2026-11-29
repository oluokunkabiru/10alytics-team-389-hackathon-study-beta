"""Validates and cleans an attempts export (README Section 6.2).

Each rule drops the rows it fails, and every dropped row is counted under the
first rule it fails, so the report adds up to the rows removed.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone

import pandas as pd

from src import config
from src.pipeline.load import ATTEMPT_COLUMNS

TRUE = {"true", "1", "yes", "t", "y"}
FALSE = {"false", "0", "no", "f", "n"}

# Longer than this on one question means the student left the app open.
MAX_TIME_S = 600
TERM_WEEKS_WINDOW = 16


def _parse_bool(s: pd.Series) -> pd.Series:
    v = s.str.strip().str.lower()
    out = pd.Series(pd.NA, index=s.index, dtype="boolean")
    out[v.isin(TRUE)] = True
    out[v.isin(FALSE)] = False
    return out


def clean_attempts(
    raw: pd.DataFrame,
    questions: pd.DataFrame,
    topics: pd.DataFrame,
) -> tuple[pd.DataFrame, dict]:
    missing = [c for c in ATTEMPT_COLUMNS if c not in raw.columns]
    if missing:
        raise ValueError(f"attempts file is missing columns: {', '.join(missing)}")

    df = raw[ATTEMPT_COLUMNS].astype(str).apply(lambda c: c.str.strip())
    report: dict = {"rows_in": len(df), "dropped": {}, "fixed": {}}
    keep = pd.Series(True, index=df.index)

    def drop(rule: str, bad: pd.Series) -> None:
        nonlocal keep
        hit = bad & keep
        report["dropped"][rule] = int(hit.sum())
        keep &= ~hit

    drop("exact_duplicate", df.duplicated(keep="first"))
    drop("missing_value", (df == "").any(axis=1) | df.isin(["nan", "None", "<NA>"]).any(axis=1))

    is_correct = _parse_bool(df["is_correct"])
    skipped = _parse_bool(df["skipped"])
    drop("bad_boolean", is_correct.isna() | skipped.isna())
    drop("correct_and_skipped", (is_correct.fillna(False) & skipped.fillna(False)).astype(bool))

    drop("bad_mode", ~df["mode"].isin(config.ATTEMPT_MODES))

    secs = pd.to_numeric(df["time_taken_s"], errors="coerce")
    drop("bad_time_taken", secs.isna() | (secs < 1) | (secs % 1 != 0))

    answered = pd.to_datetime(df["answered_at"], utc=True, errors="coerce", format="ISO8601")
    start = datetime.combine(config.TERM_START, time(), tzinfo=timezone.utc) - timedelta(days=7)
    end = start + timedelta(weeks=TERM_WEEKS_WINDOW + 1)
    drop("bad_timestamp", answered.isna())
    drop("outside_term", (answered < start) | (answered > end))

    q_topic = df["question_id"].map(questions.set_index("question_id")["topic_id"])
    drop("unknown_question", q_topic.isna())
    drop("unknown_topic", ~df["topic_id"].isin(topics["topic_id"]))
    drop("topic_mismatch", q_topic != df["topic_id"])

    # Same attempt ID with different content: keep the first one seen.
    drop("duplicate_attempt_id", df["attempt_id"].duplicated(keep="first"))

    out = df[keep].copy()
    out["is_correct"] = is_correct[keep].astype(bool)
    out["skipped"] = skipped[keep].astype(bool)
    out["time_taken_s"] = secs[keep].astype(int)
    capped = out["time_taken_s"] > MAX_TIME_S
    report["fixed"]["time_capped_at_600s"] = int(capped.sum())
    out.loc[capped, "time_taken_s"] = MAX_TIME_S
    out["answered_at"] = answered[keep]

    report["rows_out"] = len(out)
    report["rows_dropped"] = report["rows_in"] - report["rows_out"]
    return out.reset_index(drop=True), report


def enrich(clean: pd.DataFrame, questions: pd.DataFrame, topics: pd.DataFrame) -> pd.DataFrame:
    """Joins curriculum and question metadata so results roll up from question
    to objective, topic, week, subject and class."""
    topic_cols = ["topic_id", "class_id", "subject_id", "subject_name", "term", "week",
                  "topic_name", "sustainability_link"]
    q_cols = ["question_id", "objective_id", "source", "bloom_level", "difficulty_tag", "review_status"]
    out = clean.merge(topics[topic_cols], on="topic_id", how="left", validate="many_to_one")
    out = out.merge(questions[q_cols], on="question_id", how="left", validate="many_to_one")
    local = out["answered_at"].dt.tz_convert("Africa/Lagos")
    days = (local.dt.tz_localize(None).dt.normalize() - pd.Timestamp(config.TERM_START)).dt.days
    out["activity_week"] = days // 7 + 1
    return out
