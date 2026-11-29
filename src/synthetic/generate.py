"""Seeded synthetic answer logs for the public demo and model training.

    python -m src.synthetic.generate --students 2000 --seed 42 --out data/synthetic/attempts.csv

Writes three files into the output directory:

* `attempts.csv`: same columns as the Flutter app export (README Section 6.2),
  with a small share of deliberately broken rows (`--noise`) for the cleaning
  step to catch.
* `outcomes.csv`: an end-of-term exam result per student and subject. Real
  exports don't have this; it gives the readiness model (Section 7.3) a label.
* `ground_truth.json`: the hidden structure the models should recover: the
  hard topics, faulty questions and at-risk students, plus the broken-row counts.

How answers are simulated: each student has an ability, a per-subject offset
and an engagement level, and their school adds its own effect. Each week the
student may practise that week's topic (mode `weekly`) and revisit earlier
topics (mode `practice`), and is more likely to revisit topics they are weak
in. P(correct) follows a Rasch model: sigmoid(knowledge - question
difficulty). Knowledge grows with practice and fades slowly without review.
Questions with a wrong answer key behave the other way round: stronger
students "miss" them more often.
"""

from __future__ import annotations

import argparse
import json
import math
import uuid
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from src import config
from src.pipeline import load

ID_CHARS = np.array(list("ABCDEFGHJKLMNPQRSTUVWXYZ23456789"))
LAGOS = timezone(timedelta(hours=1))  # WAT, no daylight saving
DIFFICULTY_B = {"easy": -1.0, "medium": 0.0, "hard": 1.0}

N_HARD_TOPICS = 4
N_FAULTY_QUESTIONS = 2
AT_RISK_SHARE = 0.15
LEARNING_GAIN = 0.12   # knowledge gained per question practised on a topic
MAX_GAIN = 1.2
FORGET_PER_WEEK = 0.04  # knowledge lost per week since last practice


@dataclass
class Student:
    student_id: str
    school_id: str
    ability: float
    subject_offset: dict[str, float]
    engagement: float
    at_risk: bool


def _token(rng: np.random.Generator, n: int = 8) -> str:
    return "".join(rng.choice(ID_CHARS, n))


def _uuid(rng: np.random.Generator) -> str:
    return str(uuid.UUID(bytes=rng.bytes(16), version=4))


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def generate(
    n_students: int = 2000,
    seed: int = 42,
    n_schools: int = 20,
    weeks: int | None = None,
    noise: float = 0.01,
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    rng = np.random.default_rng(seed)
    topics = load.load_topics().sort_values(["week", "subject_id"]).reset_index(drop=True)
    questions = load.load_question_meta()
    weeks = weeks or int(topics["week"].max())
    subjects = sorted(topics["subject_id"].unique())

    # Hidden structure.
    hard_topics = sorted(rng.choice(topics["topic_id"], N_HARD_TOPICS, replace=False).tolist())
    topic_hardness = {t: (0.8 if t in hard_topics else 0.0) for t in topics["topic_id"]}
    faulty = sorted(rng.choice(questions["question_id"], N_FAULTY_QUESTIONS, replace=False).tolist())
    q_difficulty = {
        r.question_id: DIFFICULTY_B[r.difficulty_tag] + rng.normal(0, 0.3)
        for r in questions.itertuples()
    }
    q_by_topic = questions.groupby("topic_id")["question_id"].apply(list).to_dict()

    schools = [f"SCH-{_token(rng)}" for _ in range(n_schools)]
    school_effect = dict(zip(schools, rng.normal(0, 0.4, n_schools)))
    school_engagement = dict(zip(schools, rng.uniform(0.8, 1.15, n_schools)))

    students: list[Student] = []
    for _ in range(n_students):
        school = schools[rng.integers(n_schools)]
        at_risk = rng.random() < AT_RISK_SHARE
        ability = rng.normal(school_effect[school], 0.9) - (1.0 if at_risk else 0.0)
        engagement = rng.beta(4, 2) * school_engagement[school] * (0.45 if at_risk else 1.0)
        students.append(Student(
            student_id=f"STU-{_token(rng)}",
            school_id=school,
            ability=ability,
            subject_offset={s: rng.normal(0, 0.4) for s in subjects},
            engagement=float(np.clip(engagement, 0.03, 0.97)),
            at_risk=at_risk,
        ))

    topic_rows = topics.to_dict("records")
    topics_by_week = {w: [t for t in topic_rows if t["week"] == w] for w in range(1, weeks + 1)}
    earlier_by_week = {w: [t for t in topic_rows if t["week"] < w] for w in range(1, weeks + 1)}
    topics_by_subject = {s: [t for t in topic_rows if t["subject_id"] == s] for s in subjects}
    day_p = np.array([0.17, 0.17, 0.17, 0.17, 0.12, 0.12, 0.08])
    rows: list[dict] = []
    outcomes: list[dict] = []

    for st in students:
        practised: dict[str, int] = {}     # topic -> questions answered
        last_week: dict[str, int] = {}     # topic -> week last practised
        correct_rate: dict[str, list[int]] = {}

        def knowledge(topic: dict, now_week: int) -> float:
            tid = topic["topic_id"]
            gain = min(practised.get(tid, 0) * LEARNING_GAIN, MAX_GAIN)
            since = now_week - last_week.get(tid, topic["week"])
            return (st.ability + st.subject_offset[topic["subject_id"]]
                    - topic_hardness[tid] + gain - FORGET_PER_WEEK * since)

        def session(topic: dict, week: int, mode: str) -> None:
            tid = topic["topic_id"]
            day = int(np.searchsorted(day_p.cumsum(), rng.random()))
            start = datetime.combine(
                config.TERM_START + timedelta(days=7 * (week - 1) + day),
                time(int(rng.integers(15, 21)), int(rng.integers(0, 60))),
                tzinfo=LAGOS,
            )
            session_id = _uuid(rng)
            k = knowledge(topic, week)
            clock = start
            for qid in rng.permutation(q_by_topic[tid]):
                p = _sigmoid(k - q_difficulty[qid])
                if qid in faulty:
                    p = _sigmoid(-0.8 - 0.9 * (k - q_difficulty[qid]))
                skipped = rng.random() < 0.03 + 0.12 * (1 - p)
                correct = (not skipped) and rng.random() < p
                secs = int(np.clip(rng.lognormal(np.log(18 + 10 * (q_difficulty[qid] + 1.5)), 0.45), 3, 400))
                if skipped:
                    secs = max(2, secs // 3)
                clock += timedelta(seconds=secs)
                rows.append({
                    "attempt_id": _uuid(rng),
                    "student_id": st.student_id,
                    "school_id": st.school_id,
                    "topic_id": tid,
                    "question_id": str(qid),
                    "session_id": session_id,
                    "mode": mode,
                    "is_correct": "true" if correct else "false",
                    "skipped": "true" if skipped else "false",
                    "time_taken_s": secs,
                    "answered_at": clock.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                })
                correct_rate.setdefault(tid, []).append(int(correct))
            practised[tid] = practised.get(tid, 0) + len(q_by_topic[tid])
            last_week[tid] = week

        for week in range(1, weeks + 1):
            for topic in topics_by_week[week]:
                if rng.random() < st.engagement:
                    session(topic, week, "weekly")
            # Revisit earlier topics, favouring weak ones (what the app suggests).
            for topic in earlier_by_week[week]:
                hist = correct_rate.get(topic["topic_id"])
                weak = 1.0 if hist is None else 1.5 - np.mean(hist)
                if rng.random() < st.engagement * 0.05 * weak:
                    session(topic, week, "practice")

        # End-of-term exam per subject, from knowledge across all its topics.
        for subject in subjects:
            k = np.mean([knowledge(t, weeks + 1) for t in topics_by_subject[subject]])
            score = int(round(100 * _sigmoid(0.9 * k + 0.2 + rng.normal(0, 0.35))))
            outcomes.append({
                "student_id": st.student_id,
                "school_id": st.school_id,
                "subject_id": subject,
                "exam_score": score,
                "passed": "true" if score >= 50 else "false",
            })

    attempts = pd.DataFrame(rows)
    attempts, injected = _inject_noise(attempts, noise, rng)
    truth = {
        "seed": seed,
        "students": n_students,
        "schools": n_schools,
        "weeks": weeks,
        "hard_topics": hard_topics,
        "faulty_questions": faulty,
        "at_risk_students": sorted(s.student_id for s in students if s.at_risk),
        "injected_noise": injected,
    }
    return attempts, pd.DataFrame(outcomes), truth


def _inject_noise(df: pd.DataFrame, noise: float, rng: np.random.Generator) -> tuple[pd.DataFrame, dict]:
    """Adds the kinds of faults seen in real exports, so cleaning is exercised."""
    n = len(df)
    counts = {
        "duplicate_rows": int(n * noise * 0.4),
        "bad_time_taken": int(n * noise * 0.3),
        "unknown_question": int(n * noise * 0.1),
        "correct_and_skipped": int(n * noise * 0.1),
        "missing_student_id": int(n * noise * 0.1),
    }
    df = df.copy()
    df["time_taken_s"] = df["time_taken_s"].astype(str)
    picks = rng.permutation(n)
    cursor = 0

    def take(k: int) -> np.ndarray:
        nonlocal cursor
        idx = picks[cursor:cursor + k]
        cursor += k
        return df.index[idx]

    df.loc[take(counts["bad_time_taken"]), "time_taken_s"] = rng.choice(["0", "-5", "86400", "abc"], counts["bad_time_taken"])
    df.loc[take(counts["unknown_question"]), "question_id"] = "SS2-XXX-T1-W1-Q999"
    df.loc[take(counts["correct_and_skipped"]), ["is_correct", "skipped"]] = "true"
    df.loc[take(counts["missing_student_id"]), "student_id"] = ""
    dupes = df.loc[take(counts["duplicate_rows"])]
    df = pd.concat([df, dupes]).sample(frac=1, random_state=int(rng.integers(2**31))).reset_index(drop=True)
    return df, counts


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--students", type=int, default=2000)
    ap.add_argument("--schools", type=int, default=20)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--weeks", type=int, default=None, help="simulate up to this week (default: all)")
    ap.add_argument("--noise", type=float, default=0.01, help="share of rows to break on purpose")
    ap.add_argument("--out", type=Path, default=config.ROOT / "data/synthetic/attempts.csv")
    args = ap.parse_args()

    attempts, outcomes, truth = generate(args.students, args.seed, args.schools, args.weeks, args.noise)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    attempts.to_csv(args.out, index=False)
    outcomes.to_csv(args.out.parent / "outcomes.csv", index=False)
    (args.out.parent / "ground_truth.json").write_text(json.dumps(truth, indent=2) + "\n")
    print(f"{len(attempts):,} attempts from {args.students:,} students -> {args.out}")


if __name__ == "__main__":
    main()
