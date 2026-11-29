"""StudyBeta school dashboard (README Section 8).

    streamlit run dashboard/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from dashboard import charts  # noqa: E402
from dashboard.data import Dataset, curriculum, sample, uploaded  # noqa: E402
from src import config  # noqa: E402
from src.impact import report as impact  # noqa: E402

st.set_page_config(page_title="StudyBeta dashboard", page_icon="📘", layout="wide")

ALL = "All schools"


# ---------------------------------------------------------------- helpers

def class_view(cw: pd.DataFrame, school: str) -> pd.DataFrame:
    """Class-week table for one school, or all schools combined."""
    if school != ALL:
        cw = cw[cw["school_id"] == school]
    sums = ["students", "students_practised", "students_on_time", "answered", "correct",
            "students_rated", "students_mastered", "students_needs_work"]
    g = cw.groupby(["subject_id", "topic_id", "week", "topic_name", "sustainability_link", "taught"],
                   as_index=False)[sums].sum()
    g["accuracy"] = g["correct"] / g["answered"].where(g["answered"] > 0)
    g["practised_share"] = g["students_practised"] / g["students"]
    g["on_time_share"] = g["students_on_time"] / g["students"]
    g["mastered_share"] = g["students_mastered"] / g["students_rated"].where(g["students_rated"] > 0)
    names = curriculum()[0].drop_duplicates("subject_id").set_index("subject_id")["subject_name"]
    g["subject_name"] = g["subject_id"].map(names)
    return g


def pct(x: float | None) -> str:
    return "–" if x is None or pd.isna(x) else f"{x:.0%}"


def for_school(df: pd.DataFrame, school: str) -> pd.DataFrame:
    return df if school == ALL else df[df["school_id"] == school]


def subject_names() -> dict[str, str]:
    t = curriculum()[0]
    return dict(zip(t["subject_id"], t["subject_name"]))


# ---------------------------------------------------------------- sidebar

st.sidebar.title("StudyBeta")
st.sidebar.caption("Weekly topic mastery for SS 2, first term")

source = st.sidebar.radio("Data", ["Synthetic sample", "Upload attempts.csv"], horizontal=False)
data: Dataset | None = None
try:
    if source == "Upload attempts.csv":
        file = st.sidebar.file_uploader("CSV exported from the app's Collect results screen", type="csv")
        st.sidebar.caption("Processed in memory and not stored.")
        if file is not None:
            data = uploaded(file.getvalue(), file.name)
    else:
        data = sample()
except ValueError as e:
    st.sidebar.error(f"Couldn't use this file: {e}")

PAGES = ["This week", "Topic heatmap", "At-risk students", "Question bank", "Impact"]
# ?page=impact etc. opens a page directly, so pages can be linked.
_slug = {p.lower().replace(" ", "-"): i for i, p in enumerate(PAGES)}
page = st.sidebar.radio("Page", PAGES, index=_slug.get(st.query_params.get("page", ""), 0))

if data is None:
    st.info("Upload an `attempts.csv` exported from the StudyBeta app, or switch to the synthetic sample.")
    st.stop()

schools = sorted(data.attempts["school_id"].unique())
school = st.sidebar.selectbox("School", [ALL] + schools)

with st.sidebar.expander("Data quality"):
    r = data.report
    st.write(f"{r['rows_in']:,} rows in, **{r['rows_out']:,} kept**.")
    dropped = {k.replace("_", " "): v for k, v in r["dropped"].items() if v}
    if dropped:
        st.dataframe(pd.Series(dropped, name="rows dropped"), width="stretch")
    for k, v in r.get("fixed", {}).items():
        if v:
            st.caption(f"Fixed: {v:,} rows ({k.replace('_', ' ')}).")

st.sidebar.caption(data.label)
threshold = 0.5  # class accuracy below this means reteach

cw = class_view(data.tables["class_week"], school)


# ---------------------------------------------------------------- pages

def page_this_week() -> None:
    st.title("This week")
    max_week = int(cw["week"].max())
    week = st.select_slider("Week of the scheme of work", options=list(range(1, max_week + 1)),
                            value=min(data.week_now, max_week))
    st.caption(f"{school} · week {week}. Data runs to week {data.week_now}.")

    rows = cw[cw["week"] == week].sort_values("subject_name")
    cols = st.columns(len(rows) or 1)
    for col, (_, r) in zip(cols, rows.iterrows()):
        with col, st.container(border=True):
            st.markdown(f"**{r['subject_name']}**")
            st.markdown(f"{r['topic_name']}" + (" 🌱" if r["sustainability_link"] else ""))
            a, b = st.columns(2)
            a.metric("Practised in week", pct(r["on_time_share"]))
            b.metric("Class accuracy", pct(r["accuracy"]))
            if pd.notna(r["accuracy"]) and r["accuracy"] < threshold:
                st.markdown(":red[**⚠ Reteach before moving on**]")
            elif pd.notna(r["accuracy"]):
                st.markdown(":green[**✓ On track**]")
            st.caption(f"{int(r['students_practised']):,} of {int(r['students']):,} students have practised it.")
    if rows["sustainability_link"].any():
        st.caption("🌱 Topic carries sustainability content.")

    st.subheader("Class accuracy by week")
    st.caption(f"Grey line: reteach threshold ({threshold:.0%}). Hover for the topic and how many students practised it.")
    trend = cw[cw["taught"] & cw["accuracy"].notna()].sort_values("week")
    tab_chart, tab_table = st.tabs(["Chart", "Table"])
    with tab_chart:
        st.altair_chart(charts.accuracy_trend(trend, threshold), width="stretch", theme=None)
    with tab_table:
        st.dataframe(trend[["week", "subject_name", "topic_name", "accuracy", "practised_share", "on_time_share"]]
                     .rename(columns={"subject_name": "subject", "topic_name": "topic",
                                      "practised_share": "practised", "on_time_share": "on time"}),
                     hide_index=True, width="stretch",
                     column_config={c: st.column_config.NumberColumn(format="percent")
                                    for c in ["accuracy", "practised", "on time"]})


def page_heatmap() -> None:
    st.title("Topic heatmap")
    st.caption(f"{school}. Class accuracy on each week's topic. Red cells marked ! are below "
               f"{threshold:.0%}: reteach them before moving on.")
    taught = cw[cw["taught"] & cw["accuracy"].notna()]
    tab_chart, tab_table = st.tabs(["Chart", "Table"])
    with tab_chart:
        st.altair_chart(charts.topic_heatmap(taught, threshold), width="stretch", theme=None)
    with tab_table:
        grid = taught.pivot_table(index="subject_name", columns="week", values="accuracy")
        grid.columns = [f"Week {int(w)}" for w in grid.columns]
        grid.index.name = "subject"
        st.dataframe(grid, width="stretch",
                     column_config={c: st.column_config.NumberColumn(format="percent") for c in grid.columns})

    left, right = st.columns(2)
    with left:
        st.subheader("Topics to reteach")
        reteach = taught[taught["accuracy"] < threshold].sort_values("accuracy")
        if reteach.empty:
            st.success("No taught topic is below the reteach line.")
        else:
            st.dataframe(reteach[["subject_name", "week", "topic_name", "accuracy", "on_time_share"]]
                         .rename(columns={"subject_name": "subject", "topic_name": "topic",
                                          "on_time_share": "practised in week"}),
                         hide_index=True, width="stretch",
                         column_config={c: st.column_config.NumberColumn(format="percent")
                                        for c in ["accuracy", "practised in week"]})
    with right:
        st.subheader("Weakest topics, predicted")
        st.caption("Mean predicted chance of answering the next question correctly (weak-topic model).")
        tp = for_school(data.tables["topic_predictions"], school)
        weakest = (tp.groupby(["subject_id", "topic_name", "week"], as_index=False)["p_correct"].mean()
                   .nsmallest(6, "p_correct"))
        weakest["subject"] = weakest["subject_id"].map(subject_names())
        st.dataframe(weakest[["subject", "week", "topic_name", "p_correct"]]
                     .rename(columns={"topic_name": "topic", "p_correct": "predicted correct"}),
                     hide_index=True, width="stretch",
                     column_config={"predicted correct": st.column_config.NumberColumn(format="percent")})


def page_at_risk() -> None:
    st.title("At-risk students")
    scores = for_school(data.tables["readiness_scores"], school).copy()
    scores["subject"] = scores["subject_id"].map(subject_names())
    c1, c2 = st.columns(2)
    subject = c1.selectbox("Subject", ["All subjects"] + sorted(scores["subject"].unique()))
    cut = c2.slider("At-risk threshold (predicted chance of passing)", 0.1, 0.9,
                    float(config.READINESS_THRESHOLD), 0.05)
    if subject != "All subjects":
        scores = scores[scores["subject"] == subject]
    risk = scores[scores["p_pass"] < cut].sort_values("p_pass")

    m1, m2, m3 = st.columns(3)
    m1.metric("Students scored", f"{scores['student_id'].nunique():,}")
    m2.metric("At risk in at least one subject", f"{risk['student_id'].nunique():,}")
    m3.metric("At-risk share of student-subjects", pct(len(risk) / max(1, len(scores))))

    left, right = st.columns(2)
    with left:
        st.subheader("Predicted chance of passing")
        st.altair_chart(charts.readiness_histogram(scores, cut), width="stretch", theme=None)
    with right:
        st.subheader("Main reasons")
        reasons = (risk.loc[risk["reason_1"].fillna("") != "", "reason_1"].value_counts()
                   .rename_axis("reason").reset_index(name="students"))
        if reasons.empty:
            st.info("No at-risk students at this threshold.")
        else:
            st.altair_chart(charts.reason_bars(reasons), width="stretch", theme=None)

    st.subheader(f"Students below {cut:.0%}")
    st.caption("Random IDs only. Reasons are the factors that lowered the score most (SHAP values from the readiness model).")
    table = risk[["student_id", "school_id", "subject", "p_pass", "weekly_mastery", "coverage",
                  "reason_1", "reason_2", "reason_3"]].rename(columns={
                      "school_id": "school", "p_pass": "chance of passing", "weekly_mastery": "mastery",
                      "reason_1": "main reason", "reason_2": "second reason", "reason_3": "third reason"})
    st.dataframe(table, hide_index=True, width="stretch",
                 column_config={c: st.column_config.NumberColumn(format="percent")
                                for c in ["chance of passing", "mastery", "coverage"]})
    st.download_button("Download this list (CSV)", table.to_csv(index=False), "at-risk-students.csv", "text/csv")


def page_questions() -> None:
    st.title("Question bank")
    _, _, banks = curriculum()
    q = data.tables["question_quality"].merge(
        banks[["question_id", "question", "options", "answer", "explanation", "generator_model"]],
        on="question_id", how="left")
    q["flagged"] = q["flagged"].astype(bool)
    q["subject"] = q["topic_id"].str.split("-").str[1].map(subject_names())

    status = banks["review_status"].value_counts()
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Questions", f"{len(banks):,}")
    m2.metric("Awaiting teacher review", f"{int(status.get('draft', 0)):,}")
    m3.metric("Approved", f"{int(status.get('approved', 0)):,}")
    m4.metric("Flagged as possibly faulty", f"{int(q['flagged'].sum()):,}")

    st.subheader("Flagged questions")
    flagged = q[q["flagged"]]
    if flagged.empty:
        st.success("No question behaves like a faulty one.")
    for _, r in flagged.iterrows():
        with st.container(border=True):
            st.markdown(f":red[**⚠ {r['flag_reason']}**] · `{r['question_id']}` · {r['subject']}")
            st.markdown(f"**{r['question']}**")
            letters = "ABCD"
            for i, opt in enumerate(r["options"] if isinstance(r["options"], list) else []):
                key = " ← keyed answer" if letters[i] == r["answer"] else ""
                st.markdown(f"{letters[i]}. {opt}{key}")
            st.caption(f"{r['p_correct']:.0%} answered correctly · strong students {r['p_correct_strong']:.0%} "
                       f"vs weak students {r['p_correct_weak']:.0%} · discrimination {r['discrimination']:.2f}")

    st.subheader("Difficulty and discrimination")
    st.caption("Each dot is a question. Higher discrimination means strong students do better than weak ones, "
               "as they should. Red crosses are flagged.")
    st.altair_chart(charts.question_scatter(q), width="stretch", theme=None)

    st.subheader("All questions")
    f1, f2 = st.columns(2)
    subj = f1.selectbox("Subject ", ["All subjects"] + sorted(q["subject"].dropna().unique()))
    stat = f2.selectbox("Review status", ["All"] + sorted(q["review_status"].unique()))
    view = q if subj == "All subjects" else q[q["subject"] == subj]
    view = view if stat == "All" else view[view["review_status"] == stat]
    st.dataframe(view[["question_id", "subject", "review_status", "source", "difficulty_tag", "difficulty",
                       "p_correct", "discrimination", "skip_rate", "question"]]
                 .rename(columns={"difficulty_tag": "author's tag", "p_correct": "correct",
                                  "skip_rate": "skipped"}),
                 hide_index=True, width="stretch",
                 column_config={"correct": st.column_config.NumberColumn(format="percent"),
                                "skipped": st.column_config.NumberColumn(format="percent"),
                                "difficulty": st.column_config.NumberColumn(format="%.2f"),
                                "discrimination": st.column_config.NumberColumn(format="%.2f")})
    st.caption("To approve or reject a question, set its `review_status` in `content/question-banks/`. "
               "Only approved questions reach students in a pilot build.")


def page_impact() -> None:
    st.title("Impact")
    st.caption("Every figure is a formula over the data shown, using the assumptions below. "
               "The assumption values are placeholders until sources are added.")
    base = impact.load_assumptions()
    keys = [k for k, v in base.items() if isinstance(v, dict) and "value" in v]
    assumptions = {k: dict(v) for k, v in base.items()}
    with st.expander("Assumptions (edit to see how the figures change)"):
        cols = st.columns(2)
        for i, k in enumerate(keys):
            assumptions[k]["value"] = cols[i % 2].number_input(
                f"{k.replace('_', ' ')} ({base[k]['unit']})", value=float(base[k]["value"]),
                min_value=0.0, format="%.4f" if base[k]["value"] < 0.1 else "%.2f", key=k)
            cols[i % 2].caption(f"Source: {base[k]['source']}")

    attempts = for_school(data.attempts, school)
    cwk = for_school(data.tables["class_week"], school)
    rep = impact.compute(attempts, cwk, assumptions)
    m = rep["metrics"]
    gain = m["learning_gain"]["value"]
    tiles = [
        ("Paper saved (sheets)", f"{m['paper_saved_sheets']['value']:,}", "paper_saved_sheets"),
        ("CO₂ avoided (kg)", f"{m['co2_avoided_kg']['value']:,}", "co2_avoided_kg"),
        ("Teacher time saved (hours)", f"{m['teacher_hours_saved']['value']:,.0f}", "teacher_hours_saved"),
        ("Data saved (GB)", f"{m['data_saved_mb']['value'] / 1000:,.1f}", "data_saved_mb"),
        ("Money saved (₦)", f"{m['money_saved_ngn']['value']:,}", "money_saved_ngn"),
        ("Gaps caught early (class-topics)", f"{m['gaps_caught_early']['value']:,}", "gaps_caught_early"),
        ("Learning gain (points)", "–" if gain is None else f"{gain * 100:+.1f}",
         "learning_gain"),
    ]
    st.caption(f"{school} · {rep['observed']['students']:,} students · "
               f"{rep['observed']['questions_answered']:,} questions answered")
    for row in range(0, len(tiles), 4):
        cols = st.columns(4)
        for col, (label, value, key) in zip(cols, tiles[row:row + 4]):
            with col, st.container(border=True):
                st.metric(label, value)
                st.caption(m[key]["formula"])
                if "caveat" in m[key]:
                    st.caption(f"⚠ {m[key]['caveat']}")

    st.subheader("Projected impact at scale")
    st.caption("Per-student figures scaled linearly. The student numbers are illustrative.")
    proj = pd.DataFrame(rep["projected"]).T.rename(columns={
        "students": "Students", "paper_saved_sheets": "Paper saved (sheets)",
        "teacher_hours_saved": "Teacher hours saved", "money_saved_ngn": "Money saved (₦)",
        "co2_avoided_kg": "CO₂ avoided (kg)", "data_saved_mb": "Data saved (MB)"})
    proj.index = [i.replace("_", " ").capitalize() for i in proj.index]
    st.dataframe(proj, width="stretch", column_config={c: st.column_config.NumberColumn(format="localized")
                                                       for c in proj.columns})


{"This week": page_this_week, "Topic heatmap": page_heatmap, "At-risk students": page_at_risk,
 "Question bank": page_questions, "Impact": page_impact}[page]()
