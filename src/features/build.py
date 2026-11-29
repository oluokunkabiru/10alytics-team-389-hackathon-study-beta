"""Feature tables built from cleaned, enriched attempts.

* `student_topic`: mastery per student per topic (feeds the weak-topic model
  and the topic heatmap).
* `student_subject`: weekly mastery, coverage and habits per student per
  subject (feeds the readiness model).
* `class_week`: per school, subject and week: did the class master the topic
  taught that week? (feeds the "This week" page).
* `question_stats`: answer rates and discrimination per question (feeds the
  difficulty and quality model).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src import config


def mastery_score(correct: pd.Series, answered: pd.Series) -> pd.Series:
    """(correct + 1) / (answered + 2): the same rule as lib/logic/mastery.dart."""
    return (correct + 1) / (answered + 2)


def mastery_level(score: pd.Series, answered: pd.Series) -> pd.Series:
    level = np.select(
        [answered < config.MIN_ATTEMPTS_FOR_MASTERY,
         score >= config.MASTERED_AT,
         score >= config.DEVELOPING_AT],
        ["not_started", "mastered", "developing"],
        default="needs_work",
    )
    return pd.Series(level, index=score.index)


def as_of_week(attempts: pd.DataFrame, topics: pd.DataFrame) -> int:
    """The latest week with activity, capped at the last week of the scheme."""
    return int(min(attempts["activity_week"].max(), topics["week"].max()))


def student_topic(attempts: pd.DataFrame, week_now: int) -> pd.DataFrame:
    a = attempts.assign(
        correct=attempts["is_correct"].astype(int),
        skip=attempts["skipped"].astype(int),
        on_time=(attempts["activity_week"] == attempts["week"]).astype(int),
        review=(attempts["mode"] == "practice").astype(int),
    )
    g = a.groupby(["student_id", "school_id", "subject_id", "topic_id", "week"], as_index=False).agg(
        answered=("attempt_id", "size"),
        correct=("correct", "sum"),
        skipped=("skip", "sum"),
        sessions=("session_id", "nunique"),
        review_answers=("review", "sum"),
        practised_on_time=("on_time", "max"),
        mean_time_s=("time_taken_s", "mean"),
        first_at=("answered_at", "min"),
        last_at=("answered_at", "max"),
        last_activity_week=("activity_week", "max"),
    )
    g["accuracy"] = g["correct"] / g["answered"]
    g["mastery"] = mastery_score(g["correct"], g["answered"])
    g["mastery_level"] = mastery_level(g["mastery"], g["answered"])
    g["practised_on_time"] = g["practised_on_time"].astype(bool)
    g["weeks_since_taught"] = week_now - g["week"]
    g["weeks_since_practised"] = week_now - g["last_activity_week"]
    return g.drop(columns="last_activity_week")


def _longest_streak(weeks: pd.DataFrame, keys: list[str]) -> pd.Series:
    """Longest run of consecutive active weeks per group."""
    w = weeks[keys + ["activity_week"]].drop_duplicates().sort_values(keys + ["activity_week"])
    new_run = (w.groupby(keys)["activity_week"].diff() != 1).cumsum()
    runs = w.groupby(keys + [new_run.rename("run")]).size()
    return runs.groupby(level=keys).max()


def student_subject(attempts: pd.DataFrame, st: pd.DataFrame, topics: pd.DataFrame, week_now: int) -> pd.DataFrame:
    keys = ["student_id", "school_id", "subject_id"]
    taught = (topics[topics["week"] <= week_now].groupby("subject_id").size().rename("topics_taught"))
    a = attempts.assign(review=(attempts["mode"] == "practice").astype(int))
    g = a.groupby(keys).agg(
        answered=("attempt_id", "size"),
        correct=("is_correct", "sum"),
        skipped=("skipped", "sum"),
        sessions=("session_id", "nunique"),
        active_weeks=("activity_week", "nunique"),
        review_share=("review", "mean"),
        mean_time_s=("time_taken_s", "mean"),
    )
    t = st[st["week"] <= week_now].groupby(keys).agg(
        topics_practised=("topic_id", "nunique"),
        topics_on_time=("practised_on_time", "sum"),
        mean_mastery=("mastery", "mean"),
        min_mastery=("mastery", "min"),
        topics_mastered=("mastery_level", lambda s: int((s == "mastered").sum())),
    )
    out = g.join(t, how="left").join(_longest_streak(attempts, keys).rename("longest_streak_weeks"))
    out = out.reset_index().merge(taught, on="subject_id", how="left")
    out[["topics_practised", "topics_on_time", "topics_mastered"]] = (
        out[["topics_practised", "topics_on_time", "topics_mastered"]].fillna(0).astype(int))
    out["accuracy"] = out["correct"] / out["answered"]
    out["coverage"] = out["topics_practised"] / out["topics_taught"]
    out["on_time_share"] = out["topics_on_time"] / out["topics_taught"]
    # Taught topics never practised count at the prior (0.5) so low coverage
    # pulls weekly mastery down instead of being ignored.
    unpractised = out["topics_taught"] - out["topics_practised"]
    out["weekly_mastery"] = (
        out["mean_mastery"].fillna(0.5) * out["topics_practised"] + 0.5 * unpractised
    ) / out["topics_taught"]
    return out


def class_week(st: pd.DataFrame, attempts: pd.DataFrame, topics: pd.DataFrame, week_now: int) -> pd.DataFrame:
    students = attempts.groupby("school_id")["student_id"].nunique().rename("students")
    rated = st[st["mastery_level"] != "not_started"]
    g = st.groupby(["school_id", "subject_id", "topic_id", "week"]).agg(
        students_practised=("student_id", "nunique"),
        students_on_time=("practised_on_time", "sum"),
        answered=("answered", "sum"),
        correct=("correct", "sum"),
        mean_mastery=("mastery", "mean"),
    )
    r = rated.groupby(["school_id", "subject_id", "topic_id", "week"]).agg(
        students_rated=("student_id", "nunique"),
        students_mastered=("mastery_level", lambda s: int((s == "mastered").sum())),
        students_needs_work=("mastery_level", lambda s: int((s == "needs_work").sum())),
    )
    out = g.join(r, how="left").fillna(0).reset_index().merge(students, on="school_id")
    out = out.merge(topics[["topic_id", "topic_name", "sustainability_link"]], on="topic_id")
    for c in ["students_rated", "students_mastered", "students_needs_work", "students_on_time"]:
        out[c] = out[c].astype(int)
    out["accuracy"] = out["correct"] / out["answered"]
    out["practised_share"] = out["students_practised"] / out["students"]
    out["on_time_share"] = out["students_on_time"] / out["students"]
    out["mastered_share"] = np.where(out["students_rated"] > 0,
                                     out["students_mastered"] / out["students_rated"].clip(lower=1), np.nan)
    out["taught"] = out["week"] <= week_now
    return out.sort_values(["school_id", "subject_id", "week"]).reset_index(drop=True)


def question_stats(attempts: pd.DataFrame, questions: pd.DataFrame) -> pd.DataFrame:
    """Per-question rates plus point-biserial discrimination: the correlation
    between getting this question right and the student's accuracy on all
    their *other* answers. Low or negative values suggest a wrong key or
    confusing wording."""
    a = attempts[["student_id", "question_id", "is_correct", "skipped", "time_taken_s"]].copy()
    a["x"] = a["is_correct"].astype(float)
    tot = a.groupby("student_id")["x"].agg(["sum", "size"])
    a = a.join(tot, on="student_id")
    a = a[a["size"] > 1]
    a["y"] = (a["sum"] - a["x"]) / (a["size"] - 1)
    a["xy"], a["xx"], a["yy"] = a["x"] * a["y"], a["x"] ** 2, a["y"] ** 2
    g = a.groupby("question_id").agg(
        answered=("x", "size"), p_correct=("x", "mean"), skip_rate=("skipped", "mean"),
        mean_time_s=("time_taken_s", "mean"), ex=("x", "mean"), ey=("y", "mean"),
        exy=("xy", "mean"), exx=("xx", "mean"), eyy=("yy", "mean"),
    )
    cov = g["exy"] - g["ex"] * g["ey"]
    sd = np.sqrt((g["exx"] - g["ex"] ** 2).clip(lower=0) * (g["eyy"] - g["ey"] ** 2).clip(lower=0))
    g["discrimination"] = np.where(sd > 0, cov / sd.where(sd > 0, 1), np.nan)
    g = g.drop(columns=["ex", "ey", "exy", "exx", "eyy"]).reset_index()
    meta = questions[["question_id", "topic_id", "objective_id", "source", "bloom_level",
                      "difficulty_tag", "review_status"]]
    return meta.merge(g, on="question_id", how="left")


def build_all(attempts: pd.DataFrame, topics: pd.DataFrame, questions: pd.DataFrame) -> dict[str, pd.DataFrame]:
    week_now = as_of_week(attempts, topics)
    st = student_topic(attempts, week_now)
    return {
        "student_topic": st,
        "student_subject": student_subject(attempts, st, topics, week_now),
        "class_week": class_week(st, attempts, topics, week_now),
        "question_stats": question_stats(attempts, questions),
    }
