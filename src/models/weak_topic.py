"""Weak-topic model (README Section 7.2).

Predicts P(correct) for a student's next answer on a topic from their
history up to that point, using a gradient-boosted classifier. The baseline
is the rule the app uses today: (correct + 1) / (answered + 2) on the topic.

Training rows are past answers, each described only by what was known
before it was given. Prediction rows describe every taught topic for every
student "now", so earlier topics that are slipping show up too.
"""

from __future__ import annotations

import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

FEATURES = [
    "topic_answered",        # answers on this topic so far
    "topic_mastery",         # smoothed accuracy on this topic so far (the app's rule)
    "subject_answered",
    "subject_mastery",
    "overall_mastery",
    "weeks_since_taught",
    "weeks_since_practised",  # NaN if never practised
    "question_difficulty",    # Rasch difficulty (topic mean when predicting)
    "is_review",              # topic is from an earlier week
]


def _smooth(c, n):
    return (c + 1) / (n + 2)


def history_features(attempts: pd.DataFrame, difficulty: pd.Series) -> pd.DataFrame:
    """One row per answer, with features from strictly earlier answers."""
    a = attempts.sort_values(["student_id", "answered_at", "attempt_id"]).copy()
    x = a["is_correct"].astype(int)
    out = pd.DataFrame(index=a.index)
    for name, keys in [("topic", ["student_id", "topic_id"]),
                       ("subject", ["student_id", "subject_id"]),
                       ("overall", ["student_id"])]:
        g = a.groupby(keys, sort=False)
        n = g.cumcount()
        c = x.groupby([a[k] for k in keys], sort=False).cumsum() - x
        if name != "overall":
            out[f"{name}_answered"] = n
        out[f"{name}_mastery"] = _smooth(c, n)
    prev_week = a.groupby(["student_id", "topic_id"], sort=False)["activity_week"].shift(1)
    out["weeks_since_taught"] = a["activity_week"] - a["week"]
    out["weeks_since_practised"] = a["activity_week"] - prev_week
    out["question_difficulty"] = a["question_id"].map(difficulty)
    out["is_review"] = (a["week"] < a["activity_week"]).astype(int)
    out["y"] = x
    out["student_id"] = a["student_id"]
    return out


def current_features(
    attempts: pd.DataFrame,
    topics: pd.DataFrame,
    difficulty: pd.Series,
    questions: pd.DataFrame,
    week_now: int,
) -> pd.DataFrame:
    """One row per student x taught topic, describing the state after all answers so far."""
    a = attempts.assign(c=attempts["is_correct"].astype(int))
    students = a.groupby("student_id")["school_id"].first()
    taught = topics[topics["week"] <= week_now][["topic_id", "subject_id", "week", "topic_name"]]
    grid = students.reset_index().merge(taught, how="cross")

    t = a.groupby(["student_id", "topic_id"]).agg(n=("c", "size"), c=("c", "sum"), last=("activity_week", "max"))
    s = a.groupby(["student_id", "subject_id"]).agg(sn=("c", "size"), sc=("c", "sum"))
    o = a.groupby("student_id").agg(on=("c", "size"), oc=("c", "sum"))
    grid = grid.join(t, on=["student_id", "topic_id"]).join(s, on=["student_id", "subject_id"]).join(o, on="student_id")
    grid[["n", "c", "sn", "sc", "on", "oc"]] = grid[["n", "c", "sn", "sc", "on", "oc"]].fillna(0)

    topic_difficulty = questions.assign(d=questions["question_id"].map(difficulty)).groupby("topic_id")["d"].mean()
    grid["topic_answered"] = grid["n"]
    grid["topic_mastery"] = _smooth(grid["c"], grid["n"])
    grid["subject_answered"] = grid["sn"]
    grid["subject_mastery"] = _smooth(grid["sc"], grid["sn"])
    grid["overall_mastery"] = _smooth(grid["oc"], grid["on"])
    grid["weeks_since_taught"] = week_now - grid["week"]
    grid["weeks_since_practised"] = week_now - grid["last"]
    grid["question_difficulty"] = grid["topic_id"].map(topic_difficulty)
    grid["is_review"] = (grid["week"] < week_now).astype(int)
    return grid.drop(columns=["n", "c", "sn", "sc", "on", "oc", "last"])


def fit(train: pd.DataFrame, seed: int) -> HistGradientBoostingClassifier:
    model = HistGradientBoostingClassifier(
        max_iter=300, learning_rate=0.05, max_leaf_nodes=31,
        l2_regularization=1.0, early_stopping=True, random_state=seed,
    )
    model.fit(train[FEATURES], train["y"])
    return model


def rank_topics(model, current: pd.DataFrame) -> pd.DataFrame:
    out = current.copy()
    out["p_correct"] = model.predict_proba(out[FEATURES])[:, 1]
    out["rule_mastery"] = out["topic_mastery"]
    out["revisit_rank"] = out.groupby("student_id")["p_correct"].rank(method="first").astype(int)
    cols = ["student_id", "school_id", "subject_id", "topic_id", "topic_name", "week",
            "topic_answered", "rule_mastery", "p_correct", "revisit_rank"]
    return out[cols].sort_values(["student_id", "revisit_rank"]).reset_index(drop=True)


def feature_importance(model, data: pd.DataFrame, seed: int) -> dict[str, float]:
    from sklearn.inspection import permutation_importance

    sample = data.sample(min(len(data), 5000), random_state=seed)
    r = permutation_importance(model, sample[FEATURES], sample["y"], scoring="roc_auc",
                               n_repeats=3, random_state=seed)
    return {f: round(float(v), 4) for f, v in sorted(zip(FEATURES, r.importances_mean), key=lambda t: -t[1])}

