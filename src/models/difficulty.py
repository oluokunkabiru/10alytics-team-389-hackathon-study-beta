"""Question difficulty and quality (README Section 7.4).

A one-parameter IRT (Rasch) model, P(correct) = sigmoid(ability - difficulty),
fitted by L2-regularised joint maximum likelihood: a logistic regression on
one-hot student and question indicators. Skipped answers are left out, since
a skip says little about how hard a question is (skip rates are reported
separately).

Quality checks flag questions that behave badly:
* low or negative discrimination (strong students do no better than weak
  ones), which usually means a wrong answer key or confusing wording;
* strong students (top third by ability) answering correctly no more often
  than weak students (bottom third);
* almost everyone right or almost everyone wrong.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.linear_model import LogisticRegression

MIN_DISCRIMINATION = 0.10
VERY_EASY = 0.95
VERY_HARD = 0.15


def fit_rasch(attempts: pd.DataFrame, c: float = 10.0) -> tuple[pd.Series, pd.Series]:
    """Returns (difficulty by question_id, ability by student_id), with
    difficulty centred at 0 (positive means harder than average)."""
    a = attempts[~attempts["skipped"]]
    students = pd.Index(a["student_id"].unique())
    questions = pd.Index(a["question_id"].unique())
    rows = np.arange(len(a))
    s_idx = students.get_indexer(a["student_id"])
    q_idx = questions.get_indexer(a["question_id"])
    x = sparse.hstack([
        sparse.csr_matrix((np.ones(len(a)), (rows, s_idx)), shape=(len(a), len(students))),
        sparse.csr_matrix((np.ones(len(a)), (rows, q_idx)), shape=(len(a), len(questions))),
    ]).tocsr()
    model = LogisticRegression(C=c, fit_intercept=False, max_iter=2000)
    model.fit(x, a["is_correct"].astype(int))
    coef = model.coef_[0]
    difficulty = -coef[len(students):]
    shift = difficulty.mean()
    return (
        pd.Series(difficulty - shift, index=questions, name="difficulty"),
        pd.Series(coef[:len(students)] - shift, index=students, name="ability"),
    )


def question_quality(
    attempts: pd.DataFrame,
    question_stats: pd.DataFrame,
    difficulty: pd.Series,
    ability: pd.Series,
) -> pd.DataFrame:
    a = attempts[~attempts["skipped"]].copy()
    a["ability"] = a["student_id"].map(ability)
    lo, hi = a["ability"].quantile([1 / 3, 2 / 3])
    p_low = a[a["ability"] <= lo].groupby("question_id")["is_correct"].mean().rename("p_correct_weak")
    p_high = a[a["ability"] >= hi].groupby("question_id")["is_correct"].mean().rename("p_correct_strong")

    out = question_stats.merge(difficulty.rename("difficulty"), left_on="question_id", right_index=True, how="left")
    out = out.join(p_low, on="question_id").join(p_high, on="question_id")

    def reasons(r: pd.Series) -> str:
        found = []
        if pd.notna(r["discrimination"]) and r["discrimination"] < MIN_DISCRIMINATION:
            found.append("low discrimination: check the answer key and wording")
        if pd.notna(r["p_correct_strong"]) and r["p_correct_strong"] <= r["p_correct_weak"]:
            found.append("strong students do no better than weak students")
        if pd.notna(r["p_correct"]) and r["p_correct"] >= VERY_EASY:
            found.append("very easy")
        if pd.notna(r["p_correct"]) and r["p_correct"] <= VERY_HARD:
            found.append("very hard")
        return "; ".join(found)

    out["flag_reason"] = out.apply(reasons, axis=1)
    out["flagged"] = out["flag_reason"].str.contains("discrimination|strong students")
    return out.sort_values("difficulty", ascending=False).reset_index(drop=True)


def ai_vs_exam(quality: pd.DataFrame) -> dict:
    """Mean Rasch difficulty and discrimination of AI vs exam questions on
    topics that have both. Returns None values until exam questions exist."""
    q = quality.assign(group=np.where(quality["source"] == "ai", "ai", "exam"))
    shared = q.groupby("topic_id")["group"].nunique()
    shared = shared[shared == 2].index
    q = q[q["topic_id"].isin(shared)]
    if q.empty:
        return {"topics_compared": 0, "difficulty_gap": None, "discrimination_gap": None,
                "note": "no exam-style questions in the banks yet"}
    m = q.groupby("group")[["difficulty", "discrimination"]].mean()
    return {
        "topics_compared": int(len(shared)),
        "difficulty_gap": float(m.loc["ai", "difficulty"] - m.loc["exam", "difficulty"]),
        "discrimination_gap": float(m.loc["ai", "discrimination"] - m.loc["exam", "discrimination"]),
    }
