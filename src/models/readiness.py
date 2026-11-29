"""Readiness model (README Section 7.3).

Estimates the probability that a student passes a subject at the end of
term. It is a logistic regression on standardised features, small enough to
export as JSON weights and run inside the Flutter app with no internet.

The model learns from snapshots taken at several points in the term (for
example weeks 4, 6, 8 and 10), each labelled with the end-of-term result, so
it works mid-term, when teachers can still act. All features are rates or
shares, so they mean the same thing in week 4 as in week 10.

For a linear model on standardised features, each feature's SHAP value is
coef * (z - mean z), where z is the standardised value and mean z is its
training mean. These values explain each student's score.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from src.features import build

FEATURES = [
    "weekly_mastery",
    "coverage",
    "on_time_share",
    "streak_share",
    "sessions_per_week",
    "review_share",
]

# Reasons smaller than this (in log-odds) are too slight to show a teacher.
MIN_REASON_EFFECT = 0.1

LABELS = {
    "weekly_mastery": "mastery of taught topics",
    "coverage": "share of taught topics practised",
    "on_time_share": "topics practised in the week taught",
    "streak_share": "consistency (longest run of active weeks)",
    "sessions_per_week": "practice sessions per week",
    "review_share": "time spent revising earlier topics",
}


def snapshot(attempts: pd.DataFrame, topics: pd.DataFrame, week: int) -> pd.DataFrame:
    """Readiness features per student x subject, using only answers up to `week`.
    Students with no answers yet in a subject get the 'no evidence' values."""
    a = attempts[attempts["activity_week"] <= week]
    roster = attempts.groupby("student_id")["school_id"].first().reset_index()
    subjects = pd.DataFrame({"subject_id": sorted(topics["subject_id"].unique())})
    grid = roster.merge(subjects, how="cross")
    taught = topics[topics["week"] <= week].groupby("subject_id").size().rename("topics_taught")
    grid = grid.join(taught, on="subject_id")

    if len(a):
        st = build.student_topic(a, week)
        ss = build.student_subject(a, st, topics, week)
        cols = ["student_id", "subject_id", "weekly_mastery", "coverage", "on_time_share",
                "longest_streak_weeks", "sessions", "review_share"]
        grid = grid.merge(ss[cols], on=["student_id", "subject_id"], how="left")
    else:
        for c in ["weekly_mastery", "coverage", "on_time_share", "longest_streak_weeks", "sessions", "review_share"]:
            grid[c] = np.nan

    grid["weekly_mastery"] = grid["weekly_mastery"].fillna(0.5)
    grid[["coverage", "on_time_share", "longest_streak_weeks", "sessions", "review_share"]] = (
        grid[["coverage", "on_time_share", "longest_streak_weeks", "sessions", "review_share"]].fillna(0))
    grid["streak_share"] = grid["longest_streak_weeks"] / week
    grid["sessions_per_week"] = grid["sessions"] / week
    grid["snapshot_week"] = week
    return grid


class Readiness:
    def __init__(self, mean: np.ndarray, scale: np.ndarray, coef: np.ndarray, intercept: float):
        self.mean, self.scale, self.coef, self.intercept = mean, scale, coef, intercept

    @classmethod
    def fit(cls, data: pd.DataFrame, c: float = 1.0) -> "Readiness":
        x = data[FEATURES].to_numpy(float)
        mean, scale = x.mean(axis=0), x.std(axis=0)
        scale[scale == 0] = 1.0
        lr = LogisticRegression(C=c, max_iter=1000)
        lr.fit((x - mean) / scale, data["passed"].astype(int))
        return cls(mean, scale, lr.coef_[0], float(lr.intercept_[0]))

    def _z(self, data: pd.DataFrame) -> np.ndarray:
        return (data[FEATURES].to_numpy(float) - self.mean) / self.scale

    def predict(self, data: pd.DataFrame) -> np.ndarray:
        return 1 / (1 + np.exp(-(self._z(data) @ self.coef + self.intercept)))

    def contributions(self, data: pd.DataFrame) -> pd.DataFrame:
        """SHAP values in log-odds (z has mean 0 on the training data)."""
        return pd.DataFrame(self._z(data) * self.coef, columns=FEATURES, index=data.index)

    def explain(self, data: pd.DataFrame, top: int = 3) -> pd.DataFrame:
        """Adds p_pass and the features that lowered each score most."""
        out = data.copy()
        out["p_pass"] = self.predict(data)
        contrib = self.contributions(data)
        order = np.argsort(contrib.to_numpy(), axis=1)
        for i in range(top):
            idx = order[:, i]
            vals = contrib.to_numpy()[np.arange(len(contrib)), idx]
            shown = vals < -MIN_REASON_EFFECT
            out[f"reason_{i + 1}"] = np.where(shown, [LABELS[FEATURES[j]] for j in idx], "")
            out[f"reason_{i + 1}_effect"] = np.where(shown, vals, 0.0)
        return out

    def to_json(self, threshold: float, meta: dict) -> dict:
        return {
            "model": "logistic_regression",
            "version": 1,
            "features": FEATURES,
            "labels": LABELS,
            "mean": self.mean.round(6).tolist(),
            "scale": self.scale.round(6).tolist(),
            "coef": self.coef.round(6).tolist(),
            "intercept": round(self.intercept, 6),
            "threshold": threshold,
            "formula": "p_pass = 1 / (1 + exp(-(intercept + sum(coef[i] * (x[i] - mean[i]) / scale[i]))))",
            **meta,
        }

    @classmethod
    def from_json(cls, d: dict) -> "Readiness":
        if d["features"] != FEATURES:
            raise ValueError("readiness.json was trained on a different feature list")
        return cls(np.array(d["mean"]), np.array(d["scale"]), np.array(d["coef"]), d["intercept"])
