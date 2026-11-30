"""Writes and runs the analysis notebooks so their outputs are saved.

    python notebooks/build_notebooks.py            # all notebooks
    python notebooks/build_notebooks.py 03 04      # only these

The notebook text lives here so it can be reviewed as code. Needs the
processed data (see notebooks/README.md) and notebooks/requirements.txt.
"""

from __future__ import annotations

import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient

HERE = Path(__file__).resolve().parent

SETUP = """\
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from _style import *

require_processed()
pd.set_option("display.max_columns", 30)
pd.set_option("display.width", 140)"""


def md(text: str) -> nbformat.NotebookNode:
    return nbformat.v4.new_markdown_cell(text.strip())


def code(text: str) -> nbformat.NotebookNode:
    return nbformat.v4.new_code_cell(text.strip())


NOTEBOOKS: dict[str, tuple[str, list]] = {}

# ---------------------------------------------------------------- 01
NOTEBOOKS["01"] = ("01_data_cleaning.ipynb", [
    md("""
# 01 · Data cleaning

Checks the raw answer log the way `src.pipeline.validate` does, rule by rule, so a reader can
see what each rule removes and why. Everything here uses the seeded synthetic data
(`--seed 42`); no real student data is used.

Each rule drops only rows that passed the earlier rules, so the counts add up to the total removed.
"""),
    code(SETUP),
    code("""
from src.pipeline import load
from src.pipeline.validate import clean_attempts, enrich, MAX_TIME_S

topics = load.load_topics()
questions = load.load_question_meta()
raw = load.read_attempts(SYNTHETIC / "attempts.csv")
print(f"raw rows: {len(raw):,}   columns: {len(raw.columns)}")
raw.head()
"""),
    md("## Run the cleaning rules"),
    code("""
clean, report = clean_attempts(raw, questions, topics)
dropped = pd.Series(report["dropped"], name="rows dropped")
summary = dropped.to_frame()
summary["share of raw rows"] = (summary["rows dropped"] / report["rows_in"]).map("{:.2%}".format)
print(f"rows in {report['rows_in']:,} → rows out {report['rows_out']:,} "
      f"({report['rows_dropped']:,} dropped, {report['rows_dropped'] / report['rows_in']:.2%})")
print(f"times capped at {MAX_TIME_S} s: {report['fixed']['time_capped_at_600s']}")
summary
"""),
    code("""
hit = dropped[dropped > 0].sort_values()
fig, ax = plt.subplots(figsize=(7, 2.8))
ax.barh(hit.index.str.replace("_", " "), hit.values, color=BLUE, height=0.6)
for y, v in enumerate(hit.values):
    ax.text(v + 8, y, f"{v:,}", va="center", color=INK_2)
ax.set_title("Rows removed by each cleaning rule")
ax.set_xlabel("rows")
ax.grid(axis="y", visible=False)
ax.set_xlim(0, hit.max() * 1.15)
plt.show()
"""),
    md("""
## What the broken rows look like

One example per rule, taken from the raw file. The generator plants these faults on purpose
(duplicates from re-syncs, empty fields, a skipped answer also marked correct, impossible
answer times, and questions that are not in any bank).
"""),
    code("""
ids = raw["attempt_id"]
examples = {
    "exact duplicate": raw[raw.duplicated(keep="first")].head(1),
    "missing value": raw[(raw == "").any(axis=1)].head(1),
    "correct and skipped": raw[raw["is_correct"].str.lower().eq("true") & raw["skipped"].str.lower().eq("true")].head(1),
    "bad time taken": raw[pd.to_numeric(raw["time_taken_s"], errors="coerce").fillna(-1) < 1].head(1),
    "unknown question": raw[~raw["question_id"].isin(questions["question_id"])].head(1),
}
pd.concat(examples, names=["rule"]).droplevel(1)[
    ["question_id", "is_correct", "skipped", "time_taken_s", "answered_at"]]
"""),
    md("""
## Answer times

Most answers take under a minute. A few are hours long because the student left the app open;
those are capped at 600 seconds rather than dropped, since the answer itself is still valid.
"""),
    code("""
secs = pd.to_numeric(raw["time_taken_s"], errors="coerce")
secs = secs[secs >= 1]
print(secs.describe(percentiles=[0.5, 0.9, 0.99]).round(1).to_string())
fig, ax = plt.subplots(figsize=(7, 3))
ax.hist(clean["time_taken_s"].clip(upper=180), bins=60, color=BLUE, edgecolor="white", linewidth=0.5)
ax.set_title("Seconds per answer after cleaning (shown up to 180 s)")
ax.set_xlabel("seconds")
ax.set_ylabel("answers")
plt.show()
"""),
    md("""
## Enrich and check

`enrich` joins the curriculum and question metadata and works out the **activity week**: the
school week (Lagos time) in which the answer was given. Comparing it with the week the topic is
taught shows on-time practice versus revision.
"""),
    code("""
attempts = enrich(clean, questions, topics)
assert attempts["subject_id"].notna().all() and attempts["objective_id"].notna().all()
lag = (attempts["activity_week"] - attempts["week"]).clip(lower=-1, upper=4)
lag_share = lag.value_counts(normalize=True).sort_index()
lag_share.index = ["before taught" if i < 0 else "same week" if i == 0 else f"{i} week(s) later" if i < 4 else "4+ weeks later" for i in lag_share.index]
lag_share.map("{:.1%}".format).rename("share of answers").to_frame()
"""),
    md("## Matches the saved pipeline output"),
    code("""
saved = json.loads((PROCESSED / "validation_report.json").read_text())
assert saved["rows_out"] == report["rows_out"] and saved["dropped"] == report["dropped"]
print("Same rows and drop counts as data/processed/validation_report.json")
print({k: saved[k] for k in ["students", "schools", "as_of_week"]})
"""),
])

# ---------------------------------------------------------------- 02
NOTEBOOKS["02"] = ("02_eda.ipynb", [
    md("""
# 02 · Exploratory analysis

How students used the app over the ten-week term, and where classes struggle. Uses the
processed tables written by `src.pipeline.run` from the seeded synthetic data.
"""),
    code(SETUP),
    code("""
from src.pipeline import load

attempts = load.read_clean_attempts(PROCESSED / "attempts_clean.csv")
st = pd.read_csv(PROCESSED / "student_topic.csv")
ss = pd.read_csv(PROCESSED / "student_subject.csv")
cw = pd.read_csv(PROCESSED / "class_week.csv")
print(f"{attempts['student_id'].nunique():,} students in {attempts['school_id'].nunique()} schools, "
      f"{len(attempts):,} answers, {attempts['session_id'].nunique():,} sessions")
"""),
    md("## Answers per week, by subject"),
    code("""
weekly = (attempts.groupby(["activity_week", "subject_id"]).size()
          .unstack().reindex(columns=list(SUBJECTS)))
fig, ax = plt.subplots()
ends = weekly.iloc[-1].sort_values()
label_y = ends.copy()
for i in range(1, len(label_y)):  # keep end labels at least 180 answers apart
    label_y.iloc[i] = max(label_y.iloc[i], label_y.iloc[i - 1] + 180)
for s in SUBJECTS:
    ax.plot(weekly.index, weekly[s], color=SUBJECT_COLOR[s], marker="o", markersize=4, label=SUBJECTS[s])
    ax.text(weekly.index[-1] + 0.2, label_y[s], SUBJECTS[s], va="center", color=INK_2)
ax.set_title("Answers per week")
ax.set_xlabel("week of term")
ax.set_ylabel("answers")
ax.set_xticks(weekly.index)
ax.set_xlim(weekly.index.min() - 0.3, weekly.index.max() + 2.6)
ax.set_ylim(0)
ax.legend(loc="lower right")
plt.show()
weekly.rename(columns=SUBJECTS)
"""),
    md("""
## How each topic went

Class accuracy on each topic, pooled across schools. Topics below the 50% reteach threshold are
the ones a teacher would be told to revisit.
"""),
    code("""
topic_acc = (attempts
             .groupby(["subject_id", "topic_id", "topic_name", "week"])["is_correct"].mean()
             .rename("accuracy").reset_index().sort_values(["subject_id", "week"]))
fig, axes = plt.subplots(1, 3, figsize=(12, 4.2), sharex=True)
for ax, s in zip(axes, SUBJECTS):
    d = topic_acc[topic_acc["subject_id"] == s].iloc[::-1]
    colors = [RED if v < 0.5 else BLUE for v in d["accuracy"]]
    ax.barh([f"W{w}" for w in d["week"]], d["accuracy"], color=colors, height=0.6)
    ax.axvline(0.5, color=INK_2, linewidth=1, linestyle="--")
    ax.set_title(SUBJECTS[s])
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(plt.matplotlib.ticker.PercentFormatter(1))
    ax.grid(axis="y", visible=False)
fig.suptitle("Class accuracy by topic (red: below the 50% reteach threshold)", x=0.01, ha="left", fontsize=12)
fig.tight_layout()
plt.show()
low = topic_acc[topic_acc["accuracy"] < 0.5]
low.assign(accuracy=low["accuracy"].map("{:.0%}".format))
"""),
    md("## Mastery levels by subject"),
    code("""
levels = ["mastered", "developing", "needs_work", "not_enough_answers"]
lv = (st.assign(mastery_level=st["mastery_level"].fillna("not_enough_answers"))
      .groupby("subject_id")["mastery_level"].value_counts(normalize=True)
      .unstack().reindex(columns=levels).fillna(0))
lv
"""),
    md("""
## Practice habits

Coverage is the share of taught topics a student practised at all; on-time share is the share
practised in the week they were taught. Both feed the readiness model.
"""),
    code("""
fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), sharey=True)
for ax, col, title in [(axes[0], "coverage", "Coverage of taught topics"),
                       (axes[1], "on_time_share", "Topics practised in the week taught")]:
    ax.hist(ss[col], bins=np.linspace(0, 1, 11), color=BLUE, edgecolor="white", linewidth=1)
    ax.set_title(title)
    ax.xaxis.set_major_formatter(plt.matplotlib.ticker.PercentFormatter(1))
axes[0].set_ylabel("student × subject")
fig.tight_layout()
plt.show()
ss[["coverage", "on_time_share", "weekly_mastery", "active_weeks", "review_share"]].describe().round(2)
"""),
    md("## Do schools differ?"),
    code("""
school = (attempts.groupby("school_id")
          .agg(students=("student_id", "nunique"), answers=("attempt_id", "size"), accuracy=("is_correct", "mean"))
          .assign(answers_per_student=lambda d: d["answers"] / d["students"])
          .sort_values("accuracy"))
print(f"school accuracy ranges from {school['accuracy'].min():.0%} to {school['accuracy'].max():.0%}")
school.round(3)
"""),
    md("## Skips"),
    code("""
skips = attempts.groupby("subject_id")["skipped"].mean().rename(index=SUBJECTS)
print("skip rate by subject:")
print(skips.map("{:.1%}".format).to_string())
"""),
])

# ---------------------------------------------------------------- 03
NOTEBOOKS["03"] = ("03_weak_topic_model.ipynb", [
    md("""
# 03 · Weak-topic model

Predicts whether a student will answer their next question on a topic correctly, using only what
was known before that answer. The baseline is the rule the app uses today, (correct + 1) /
(answered + 2) on that topic.

This notebook repeats the training in `src.models.train` with the same 80/20 split by student
(seed 42), so the numbers match `models/metrics.json`.
"""),
    code(SETUP),
    code("""
from sklearn.metrics import roc_auc_score, roc_curve, brier_score_loss
from sklearn.calibration import calibration_curve
from src.pipeline import load
from src.models import difficulty as diff, weak_topic as wt
from src.models.train import split_students
from src.features.build import as_of_week

topics = load.load_topics()
questions = load.load_question_meta()
attempts = load.read_clean_attempts(PROCESSED / "attempts_clean.csv")
test_ids = split_students(attempts["student_id"], 42)
is_test = attempts["student_id"].isin(test_ids)
b_train, _ = diff.fit_rasch(attempts[~is_test])   # difficulty from training students only
hist = wt.history_features(attempts, b_train)
train, test = hist[~hist["student_id"].isin(test_ids)], hist[hist["student_id"].isin(test_ids)]
print(f"training answers {len(train):,}  test answers {len(test):,}  (test students {len(test_ids)})")
"""),
    code("""
model = wt.fit(train, 42)
p = model.predict_proba(test[wt.FEATURES])[:, 1]
res = pd.DataFrame({
    "AUC": [roc_auc_score(test["y"], p), roc_auc_score(test["y"], test["topic_mastery"])],
    "Brier": [brier_score_loss(test["y"], p), brier_score_loss(test["y"], test["topic_mastery"])],
}, index=["weak-topic model", "app rule (baseline)"]).round(4)
saved = json.loads((ROOT / "models/metrics.json").read_text())["weak_topic"]
assert abs(res.loc["weak-topic model", "AUC"] - saved["auc"]) < 1e-3
res
"""),
    code("""
fig, axes = plt.subplots(1, 2, figsize=(10, 4))
ax = axes[0]
for score, label, color in [(p, "weak-topic model", BLUE), (test["topic_mastery"], "app rule", "#f47230")]:
    fpr, tpr, _ = roc_curve(test["y"], score)
    ax.plot(fpr, tpr, color=color, label=f"{label} (AUC {roc_auc_score(test['y'], score):.2f})")
ax.plot([0, 1], [0, 1], color=AXIS, linewidth=1, linestyle="--")
ax.set_title("ROC on test students")
ax.set_xlabel("false positive rate")
ax.set_ylabel("true positive rate")
ax.legend(loc="lower right")

ax = axes[1]
frac, mean_p = calibration_curve(test["y"], p, n_bins=10)
ax.plot([0, 1], [0, 1], color=AXIS, linewidth=1, linestyle="--")
ax.plot(mean_p, frac, color=BLUE, marker="o", markersize=5)
ax.set_title("Calibration: predicted vs actual")
ax.set_xlabel("predicted chance of a correct answer")
ax.set_ylabel("share actually correct")
fig.tight_layout()
plt.show()
"""),
    md("""
## What the model relies on

Permutation importance: how much test AUC falls when one feature is shuffled. A feature at zero
adds nothing the others don't already carry.
"""),
    code("""
imp = pd.Series(wt.feature_importance(model, test, 42)).sort_values()
fig, ax = plt.subplots(figsize=(7, 3.4))
ax.barh(imp.index.str.replace("_", " "), imp.values, color=BLUE, height=0.6)
ax.set_title("Drop in AUC when the feature is shuffled")
ax.grid(axis="y", visible=False)
plt.show()
imp.sort_values(ascending=False).round(4).rename("AUC drop").to_frame()
"""),
    md("""
## Does it find the hard topics?

The synthetic generator planted four topics that are harder than the rest. Averaging each
student's current predicted chance of a correct answer by topic, the weakest topics should be
those four. (Real data has no answer key like this; it is a check that the method works.)
"""),
    code("""
truth = json.loads((SYNTHETIC / "ground_truth.json").read_text())
ranked = pd.read_csv(PROCESSED / "topic_predictions.csv")
by_topic = (ranked.groupby(["topic_id", "topic_name"])["p_correct"].mean()
            .reset_index().sort_values("p_correct"))
by_topic["planted hard"] = by_topic["topic_id"].isin(truth["hard_topics"])
d = by_topic.head(12).iloc[::-1]
fig, ax = plt.subplots(figsize=(8, 4))
ax.barh(d["topic_id"] + "  " + d["topic_name"].str.slice(0, 32), d["p_correct"],
        color=[CRITICAL if h else BLUE for h in d["planted hard"]], height=0.6)
ax.set_title("Twelve weakest topics by predicted chance of a correct answer")
ax.set_xlim(0, 1)
ax.xaxis.set_major_formatter(plt.matplotlib.ticker.PercentFormatter(1))
ax.grid(axis="y", visible=False)
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=CRITICAL), plt.Rectangle((0, 0), 1, 1, color=BLUE)],
          labels=["planted hard topic", "other topic"], loc="lower right")
plt.show()
found = set(by_topic.head(4)["topic_id"]) & set(truth["hard_topics"])
print(f"planted hard topics among the 4 weakest predicted: {len(found)}/4")
print("missed:", sorted(set(truth["hard_topics"]) - found))
"""),
])

# ---------------------------------------------------------------- 04
NOTEBOOKS["04"] = ("04_readiness_model.ipynb", [
    md("""
# 04 · Readiness model

Estimates each student's chance of passing a subject at the end of term. It is a logistic
regression on six standardised features, small enough to run inside the Flutter app.

Training rows are **snapshots** at weeks 4, 6, 8 and 10, each labelled with the end-of-term
result, so the model also works mid-term while there is still time to help. The split matches
`src.models.train` (80/20 by student, seed 42).
"""),
    code(SETUP),
    code("""
from sklearn.metrics import roc_auc_score, brier_score_loss
from sklearn.calibration import calibration_curve
from src.pipeline import load
from src.models import readiness as rd
from src.models.train import split_students, SNAPSHOT_WEEKS
from src import config

topics = load.load_topics()
attempts = load.read_clean_attempts(PROCESSED / "attempts_clean.csv")
outcomes = pd.read_csv(SYNTHETIC / "outcomes.csv", dtype={"student_id": str})
outcomes["passed"] = outcomes["passed"].astype(str).str.lower().eq("true")
print(f"pass rate across student × subject: {outcomes['passed'].mean():.1%}")

snaps = pd.concat([rd.snapshot(attempts, topics, w) for w in SNAPSHOT_WEEKS])
snaps = snaps.merge(outcomes[["student_id", "subject_id", "passed"]], on=["student_id", "subject_id"])
test_ids = split_students(attempts["student_id"], 42)
test = snaps["student_id"].isin(test_ids)
model = rd.Readiness.fit(snaps[~test])
pr = model.predict(snaps[test])
y = snaps.loc[test, "passed"].astype(int)
print(f"snapshots: {len(snaps):,} ({(~test).sum():,} train, {test.sum():,} test)")
"""),
    code("""
base = snaps.loc[~test, "passed"].mean()
res = pd.DataFrame({
    "AUC": [roc_auc_score(y, pr), roc_auc_score(y, snaps.loc[test, "weekly_mastery"]), None],
    "Brier": [brier_score_loss(y, pr), None, brier_score_loss(y, np.full(len(y), base))],
}, index=["readiness model", "mastery alone", "base rate"]).round(4)
res
"""),
    md("## How early can it warn?"),
    code("""
wk = snaps.loc[test, "snapshot_week"].to_numpy()
by_week = pd.DataFrame({
    "model AUC": [roc_auc_score(y[wk == w], pr[wk == w]) for w in SNAPSHOT_WEEKS],
    "mastery-alone AUC": [roc_auc_score(y[wk == w], snaps.loc[test, "weekly_mastery"][wk == w]) for w in SNAPSHOT_WEEKS],
}, index=pd.Index(SNAPSHOT_WEEKS, name="snapshot week")).round(3)
fig, ax = plt.subplots(figsize=(7, 3.4))
ax.plot(by_week.index, by_week["model AUC"], color=BLUE, marker="o", label="readiness model")
ax.plot(by_week.index, by_week["mastery-alone AUC"], color="#f47230", marker="o", label="mastery alone")
for w, v in by_week["model AUC"].items():
    ax.annotate(f"{v:.3f}", (w, v), textcoords="offset points", xytext=(0, 8), ha="center", color=INK_2)
ax.set_title("AUC on test students at each point in the term")
ax.set_xlabel("week of snapshot")
ax.set_xticks(SNAPSHOT_WEEKS)
ax.set_ylim(0.8, 1.0)
ax.legend(loc="lower right")
plt.show()
by_week
"""),
    md("""
## Calibration

When the model says 30%, about 30% of those students should pass. Calibration matters because the
app shows the percentage to students.
"""),
    code("""
frac, mean_p = calibration_curve(y, pr, n_bins=10)
fig, ax = plt.subplots(figsize=(4.5, 4.2))
ax.plot([0, 1], [0, 1], color=AXIS, linewidth=1, linestyle="--")
ax.plot(mean_p, frac, color=BLUE, marker="o", markersize=5)
ax.set_title("Predicted vs actual pass rate")
ax.set_xlabel("predicted chance of passing")
ax.set_ylabel("share who passed")
plt.show()
"""),
    md("""
## What drives the score

Coefficients are per standard deviation of each feature. Mastery of taught topics dominates; on
this synthetic data the other habits add little once mastery is known, because the simulation
links exam results mainly to mastery.
"""),
    code("""
coef = pd.Series(model.coef, index=[rd.LABELS[f] for f in rd.FEATURES]).sort_values()
fig, ax = plt.subplots(figsize=(7, 3.2))
ax.barh(coef.index, coef.values, color=[RED if v < 0 else BLUE for v in coef.values], height=0.6)
ax.axvline(0, color=INK_2, linewidth=1)
ax.set_title("Effect on log-odds of passing, per standard deviation")
ax.grid(axis="y", visible=False)
plt.show()
coef.round(3).rename("coefficient").to_frame()
"""),
    md("""
## Explaining one student

Each reason is the feature's exact SHAP value for a linear model, coef × (z − mean z). Reasons
under 0.1 in log-odds are hidden as too slight to act on. The Flutter app computes the same
numbers on the phone (checked by `test/readiness_test.dart`).
"""),
    code("""
scores = pd.read_csv(PROCESSED / "readiness_scores.csv")
example = scores[scores["at_risk"]].sort_values("p_pass").iloc[len(scores[scores["at_risk"]]) // 2]
print(f"student {example['student_id']} · {SUBJECTS[example['subject_id']]} · week {example['snapshot_week']}")
print(f"predicted chance of passing: {example['p_pass']:.0%}  (at risk below {config.READINESS_THRESHOLD:.0%})")
for i in (1, 2, 3):
    if isinstance(example[f"reason_{i}"], str):
        print(f"  lowered by: {example[f'reason_{i}']}  ({example[f'reason_{i}_effect']:+.2f} log-odds)")
"""),
    md("## At risk now (week 10)"),
    code("""
risk = scores.groupby("subject_id").agg(students=("student_id", "nunique"), at_risk=("at_risk", "sum"))
risk["share"] = (risk["at_risk"] / risk["students"]).map("{:.0%}".format)
truth = json.loads((SYNTHETIC / "ground_truth.json").read_text())
any_risk = scores.groupby("student_id")["at_risk"].any()
print(f"students at risk in at least one subject: {any_risk.sum():,} of {len(any_risk):,}")
mean_p = scores[scores["student_id"].isin(test_ids)].groupby("student_id")["p_pass"].mean()
print(f"AUC for finding the generator's planted at-risk students (test students): "
      f"{roc_auc_score(mean_p.index.isin(truth['at_risk_students']), -mean_p):.2f}")
risk.rename(index=SUBJECTS)
"""),
])

# ---------------------------------------------------------------- 05
NOTEBOOKS["05"] = ("05_question_difficulty.ipynb", [
    md("""
# 05 · Question difficulty and quality

Fits a Rasch (one-parameter item response) model: each answer's chance of being correct depends on
the student's ability minus the question's difficulty. Unlike raw percent-correct, difficulty is
then fair to questions answered mostly by strong or mostly by weak students.

Discrimination is the point-biserial correlation between getting the question right and the
student's score on the rest of the topic. A question that strong students get wrong as often as
weak students usually has a wrong answer key or confusing wording.
"""),
    code(SETUP),
    code("""
from src.pipeline import load
from src.models import difficulty as diff

attempts = load.read_clean_attempts(PROCESSED / "attempts_clean.csv")
qstats = pd.read_csv(PROCESSED / "question_stats.csv")
b, ability = diff.fit_rasch(attempts)
quality = diff.question_quality(attempts, qstats, b, ability)
print(f"{len(b)} questions, {len(ability):,} students")
print(f"difficulty range {b.min():+.2f} to {b.max():+.2f} (0 = average question)")
"""),
    md("## Difficulty against percent correct"),
    code("""
fig, ax = plt.subplots(figsize=(7, 4))
for s in SUBJECTS:
    d = quality[quality["topic_id"].str.contains(f"-{s}-")]
    ax.scatter(d["p_correct"], d["difficulty"], s=36, color=SUBJECT_COLOR[s], label=SUBJECTS[s],
               edgecolor="white", linewidth=1)
ax.set_title("Rasch difficulty vs share answered correctly")
ax.set_xlabel("share correct")
ax.set_ylabel("difficulty (logits)")
ax.xaxis.set_major_formatter(plt.matplotlib.ticker.PercentFormatter(1))
ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.12), ncol=3)
plt.show()
"""),
    md("""
## Were the written difficulty tags right?

Each draft question was tagged easy, medium or hard when it was written. If the tags are useful,
measured difficulty should rise from easy to hard.
"""),
    code("""
order = ["easy", "medium", "hard"]
tag = quality.groupby("difficulty_tag")["difficulty"].describe().reindex(order)
fig, ax = plt.subplots(figsize=(6, 3.4))
ax.boxplot([quality.loc[quality["difficulty_tag"] == t, "difficulty"] for t in order],
           tick_labels=order, widths=0.5, patch_artist=True,
           boxprops=dict(facecolor="#d6e6fa", edgecolor=BLUE), medianprops=dict(color=BLUE, linewidth=2),
           whiskerprops=dict(color=AXIS), capprops=dict(color=AXIS), flierprops=dict(markeredgecolor=AXIS))
ax.set_title("Measured difficulty by the tag given when written")
ax.set_ylabel("difficulty (logits)")
ax.grid(axis="x", visible=False)
plt.show()
tag[["count", "mean", "50%", "min", "max"]].round(2)
"""),
    md("## Questions to send back for review"),
    code("""
fig, ax = plt.subplots(figsize=(7, 4))
ok, bad = quality[~quality["flagged"]], quality[quality["flagged"]]
ax.scatter(ok["difficulty"], ok["discrimination"], s=30, color=BLUE, edgecolor="white", linewidth=1, label="looks fine")
ax.scatter(bad["difficulty"], bad["discrimination"], s=70, color=CRITICAL, marker="X", label="flagged for review")
for _, r in bad.iterrows():
    ax.annotate(r["question_id"], (r["difficulty"], r["discrimination"]), textcoords="offset points",
                xytext=(-8, 0), ha="right", va="center", color=INK)
ax.axhline(diff.MIN_DISCRIMINATION, color=INK_2, linewidth=1, linestyle="--")
ax.set_title("Discrimination vs difficulty")
ax.set_xlabel("difficulty (logits)")
ax.set_ylabel("discrimination")
ax.legend(loc="lower left")
plt.show()
bad[["question_id", "p_correct", "p_correct_weak", "p_correct_strong", "discrimination", "flag_reason"]].round(3)
"""),
    code("""
truth = json.loads((SYNTHETIC / "ground_truth.json").read_text())
flagged = set(bad["question_id"])
print(f"planted faulty questions found: {len(flagged & set(truth['faulty_questions']))}/{len(truth['faulty_questions'])}")
print(f"flagged but not planted: {sorted(flagged - set(truth['faulty_questions'])) or 'none'}")
"""),
    md("""
## Very easy and very hard questions

These are not faults, but a bank full of them tells students little. They are listed for the
teacher reviewing the bank.
"""),
    code("""
extreme = quality[quality["flag_reason"].str.contains("very easy|very hard") & ~quality["flagged"]]
print(f"{len(extreme)} questions are very easy or very hard (p_correct ≥ {diff.VERY_EASY:.0%} or ≤ {diff.VERY_HARD:.0%})")
extreme[["question_id", "difficulty_tag", "p_correct", "difficulty", "flag_reason"]].round(3)
"""),
])

# ---------------------------------------------------------------- 07
NOTEBOOKS["07"] = ("07_impact_assessment.ipynb", [
    md("""
# 07 · Impact assessment

Turns usage into paper, carbon, teacher time, data and money saved, using the editable assumptions
in `src/impact/assumptions.yaml`.

> **Every assumption is still a placeholder** until the team adds a source. Treat the figures
> below as a worked method, not as results to quote.
"""),
    code(SETUP),
    code("""
from src.pipeline import load
from src.impact import report as impact

attempts = load.read_clean_attempts(PROCESSED / "attempts_clean.csv")
cw = pd.read_csv(PROCESSED / "class_week.csv")
assumptions = impact.load_assumptions()
pd.DataFrame({k: {"value": v["value"], "unit": v["unit"], "source": v["source"]}
              for k, v in assumptions.items() if isinstance(v, dict) and "value" in v}).T
"""),
    md("## The figures for this term"),
    code("""
r = impact.compute(attempts, cw, assumptions)
table = pd.DataFrame({k: {"value": m["value"], "formula": m["formula"]} for k, m in r["metrics"].items()}).T
print(r["observed"])
table
"""),
    md("""
## Which assumption matters most?

Each assumption is moved 50% down and 50% up while the others stay fixed, and the money saved is
recalculated. The longest bars are the assumptions most worth sourcing first.
"""),
    code("""
import copy
keys = ["questions_per_printed_page", "naira_per_page", "full_bank_mb_per_student", "naira_per_mb"]
base = r["metrics"]["money_saved_ngn"]["value"]
rows = []
for k in keys:
    out = []
    for f in (0.5, 1.5):
        a = copy.deepcopy(assumptions)
        a[k]["value"] = assumptions[k]["value"] * f
        out.append(impact.compute(attempts, cw, a)["metrics"]["money_saved_ngn"]["value"])
    rows.append({"assumption": k, "at -50%": out[0], "at +50%": out[1]})
sens = pd.DataFrame(rows).set_index("assumption")
sens["swing"] = (sens["at +50%"] - sens["at -50%"]).abs()
sens = sens.sort_values("swing")
fig, ax = plt.subplots(figsize=(8, 3.2))
for i, (k, row) in enumerate(sens.iterrows()):
    ax.barh(i, row["at -50%"] - base, left=base, color=RED, height=0.55, label="assumption 50% lower" if i == 0 else None)
    ax.barh(i, row["at +50%"] - base, left=base, color=BLUE, height=0.55, label="assumption 50% higher" if i == 0 else None)
ax.axvline(base, color=INK_2, linewidth=1)
ax.legend(loc="lower right")
ax.set_yticks(range(len(sens)), sens.index.str.replace("_", " "))
ax.set_title(f"Money saved (₦) when one assumption moves ±50% (base ₦{base:,.0f})")
ax.xaxis.set_major_formatter(plt.matplotlib.ticker.FuncFormatter(lambda v, _: f"₦{v/1e3:,.0f}k"))
ax.grid(axis="y", visible=False)
plt.show()
sens.drop(columns="swing").map(lambda v: f"₦{v:,.0f}")
"""),
    md("## Projections"),
    code("""
proj = pd.DataFrame(r["projected"]).T
print("Linear scaling of per-student figures. Teacher hours really scale with classes, not students.")
proj
"""),
    md("""
## Learning gain, with a caveat

Accuracy on revision sessions compared with the first session on the same topic.
"""),
    code("""
g = r["metrics"]["learning_gain"]
print(f"first-session accuracy {g['inputs']['first_session_accuracy']:.1%} → "
      f"revision accuracy {g['inputs']['revision_accuracy']:.1%} "
      f"(gain {g['value']:+.1%}, {g['inputs']['student_topics_revisited']:,} student-topics)")
print()
print(g["caveat"])
"""),
    code("""
saved = json.loads((ROOT / "docs/impact-report.json").read_text())
same = all(saved["metrics"][k]["value"] == r["metrics"][k]["value"] for k in r["metrics"])
print("Matches docs/impact-report.json" if same else "Differs from docs/impact-report.json: rerun python -m src.impact.report")
"""),
])

# ---------------------------------------------------------------- findings
# Written from the seeded run (--seed 42). Rerun and update if the data changes.
FINDINGS = {
    "01": """
## What we found

- 4,027 of 438,215 raw rows (0.9%) were removed. Re-sync duplicates were the largest group (1,745),
  followed by impossible answer times (974).
- 335 answers over 600 seconds were capped rather than dropped.
- 82% of answers were given in the week the topic was taught; the rest are revision.
""",
    "02": """
## What we found

- Practice grows through the term, from about 35,800 answers in week 1 to about 51,000 in week 10.
- Fifteen of the 30 topics fall below the 50% reteach threshold: six in Geography, five in Biology
  and four in Agricultural Science. Overall accuracy is lower than with the first 30-question
  banks because each topic now has harder questions (47 of the 300 are tagged hard).
- *Farmstead planning* (Agricultural Science week 7) is the weakest topic at 37%, followed by
  *Pollution* (Biology week 5) at 38%.
- Schools differ widely, from 36% to 58% accuracy, so the dashboard compares each school with
  itself rather than ranking schools.
""",
    "03": """
## What we found

- On 399 held-out students the model reaches AUC 0.77, against 0.65 for the app's current rule.
- Question difficulty and the student's overall mastery carry most of the signal, followed by
  subject mastery. Mastery on the topic itself adds little once those are known.
- All four planted hard topics are among the four weakest predicted.
- These are results on synthetic data. They show the method works, not how it will do in schools.
""",
    "04": """
## What we found

- AUC is 0.92 at week 4 and 0.96 at week 10, so the model can warn teachers with six weeks of term
  left.
- It is well calibrated (Brier 0.091 against 0.223 for the base rate), which matters because the
  app shows the percentage to students.
- It beats mastery alone (AUC 0.94 against 0.89). With ten questions per topic, the share of taught
  topics a student practises adds clear signal on top of mastery. Real data will show whether
  this holds.
- At week 10, 915 of 1,999 students are at risk in at least one subject.
""",
    "05": """
## What we found

- Both planted faulty questions are flagged, with no false flags. In each, weak students do better
  than strong ones, which is the sign of a wrong answer key.
- The difficulty tags given when the questions were written hold: easy questions measure easier
  than medium ones, and medium easier than hard (mean difficulty -0.66, +0.23 and +1.12).
- One question, SS2-BIO-T1-W5-Q010, is answered correctly by under 15% of students and should be
  checked by a teacher before approval.
""",
    "07": """
## What we found

- With the placeholder assumptions, this term's usage saves about 43,400 printed sheets, 900
  teacher hours and ₦918,000.
- Questions per printed page and price per page drive most of the money figure; source those two
  first.
- Revision accuracy is 21 points above first-attempt accuracy, but part of this is regression to
  the mean. Only a pilot with a comparison group can measure the real learning gain.
""",
}
for _key, _text in FINDINGS.items():
    NOTEBOOKS[_key][1].append(md(_text))


def build(key: str) -> Path:
    name, cells = NOTEBOOKS[key]
    nb = nbformat.v4.new_notebook(cells=cells)
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    NotebookClient(nb, timeout=600, kernel_name="python3", resources={"metadata": {"path": str(HERE)}}).execute()
    path = HERE / name
    nbformat.write(nb, path)
    return path


if __name__ == "__main__":
    for key in sys.argv[1:] or list(NOTEBOOKS):
        print("built", build(key).name, flush=True)
