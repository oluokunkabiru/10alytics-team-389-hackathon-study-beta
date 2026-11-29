"""Altair charts for the dashboard.

Colours follow the validated reference palette: subjects take categorical
slots 1-3 in a fixed order (they pass the all-pairs check), accuracy against
the reteach threshold uses the blue/red diverging pair with a grey midpoint,
and status red is kept for "needs attention" only, always next to a label.
"""

from __future__ import annotations

import altair as alt
import pandas as pd

SUBJECT_ORDER = ["Agricultural Science", "Biology", "Geography"]
SERIES = ["#257de0", "#f47230", "#00b894"]  # slots 1-3, never re-ordered by filters
DIVERGING = ["#ec4647", "#efefef", "#257de0"]  # below / at / above threshold
CRITICAL = "#dc3c3d"
INK = "#191919"
INK_2 = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"

subject_color = alt.Scale(domain=SUBJECT_ORDER, range=SERIES)


def _style(chart: alt.Chart) -> alt.Chart:
    return (chart
            .configure_view(stroke=None)
            .configure_axis(gridColor=GRID, domainColor=AXIS, tickColor=AXIS,
                            labelColor=INK_2, titleColor=INK_2, labelFontSize=12, titleFontSize=12,
                            titleFontWeight="normal")
            .configure_legend(labelColor=INK_2, titleColor=INK_2, orient="top", title=None,
                              labelFontSize=12, symbolStrokeWidth=2)
            .configure(font="system-ui, -apple-system, 'Segoe UI', sans-serif"))


def _dodge(df: pd.DataFrame, col: str, gap: float) -> pd.DataFrame:
    """Spreads end-of-line labels apart so they never overlap."""
    df = df.sort_values(col)
    ys = df[col].tolist()
    for i in range(1, len(ys)):
        ys[i] = max(ys[i], ys[i - 1] + gap)
    df["label_y"] = ys
    return df


def accuracy_trend(df: pd.DataFrame, threshold: float) -> alt.Chart:
    """Class accuracy by week, one line per subject, with a hover crosshair."""
    last_week = max(2, int(df["week"].max()))
    base = alt.Chart(df).encode(
        # Extra room after the last week holds the end-of-line labels.
        x=alt.X("week:Q", title="Week", scale=alt.Scale(domain=[1, last_week + 2.2], nice=False),
                axis=alt.Axis(values=list(range(1, last_week + 1)), format="d", grid=False)),
        y=alt.Y("accuracy:Q", title="Class accuracy", scale=alt.Scale(domain=[0, 1]),
                axis=alt.Axis(format="%", tickCount=5)),
        color=alt.Color("subject_name:N", scale=subject_color, legend=alt.Legend(title=None, orient="top")),
    )
    hover = alt.selection_point(fields=["week"], nearest=True, on="pointerover", empty=False, clear="pointerout")
    lines = base.mark_line(strokeWidth=2, interpolate="monotone")
    points = base.mark_point(filled=True, size=64, stroke="white", strokeWidth=2, opacity=1)
    tooltip = [alt.Tooltip("subject_name:N", title="Subject"), alt.Tooltip("week:Q", title="Week"),
               alt.Tooltip("topic_name:N", title="Topic"), alt.Tooltip("accuracy:Q", title="Accuracy", format=".0%"),
               alt.Tooltip("practised_share:Q", title="Students practised", format=".0%")]
    hits = alt.Chart(df).mark_rule(strokeWidth=24, opacity=0).encode(x="week:Q").add_params(hover)
    crosshair = alt.Chart(df).mark_rule(color=AXIS, strokeWidth=1).encode(x="week:Q").transform_filter(hover)
    hovered = base.mark_point(filled=True, size=110, stroke="white", strokeWidth=2, opacity=1).encode(
        tooltip=tooltip).transform_filter(hover)
    rule = alt.Chart(pd.DataFrame({"y": [threshold]})).mark_rule(color=INK_2, strokeWidth=1).encode(y="y:Q")
    last = _dodge(df.loc[df.groupby("subject_name")["week"].idxmax()].copy(), "accuracy", gap=0.085)
    end_labels = alt.Chart(last).mark_text(align="left", dx=10, fontSize=12, color=INK).encode(
        x="week:Q", y="label_y:Q", text="subject_name:N")
    chart = alt.layer(rule, lines, points, hits, crosshair, hovered, end_labels).properties(
        height=300)
    return _style(chart)


def topic_heatmap(df: pd.DataFrame, threshold: float) -> alt.Chart:
    """Subject x week, coloured by class accuracy relative to the reteach threshold."""
    tooltip = [alt.Tooltip("subject_name:N", title="Subject"), alt.Tooltip("week:O", title="Week"),
               alt.Tooltip("topic_name:N", title="Topic"),
               alt.Tooltip("accuracy:Q", title="Class accuracy", format=".0%"),
               alt.Tooltip("practised_share:Q", title="Students practised", format=".0%"),
               alt.Tooltip("on_time_share:Q", title="Practised in week taught", format=".0%")]
    cells = alt.Chart(df).mark_rect(cornerRadius=4, stroke="white", strokeWidth=2).encode(
        x=alt.X("week:O", title="Week", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("subject_name:N", title=None, sort=SUBJECT_ORDER),
        color=alt.Color("accuracy:Q", title="Class accuracy",
                        scale=alt.Scale(domain=[threshold - 0.3, threshold, threshold + 0.3],
                                        range=DIVERGING, clamp=True),
                        legend=alt.Legend(format="%", orient="top", gradientLength=220, title="Class accuracy")),
        tooltip=tooltip,
    )
    flags = alt.Chart(df[df["accuracy"] < threshold]).mark_text(text="!", fontWeight="bold", color=INK,
                                                                  fontSize=14).encode(
        x="week:O", y=alt.Y("subject_name:N", sort=SUBJECT_ORDER), tooltip=tooltip)
    return _style(alt.layer(cells, flags).properties(height=alt.Step(44)))


def readiness_histogram(df: pd.DataFrame, threshold: float) -> alt.Chart:
    bars = alt.Chart(df).mark_bar(color=SERIES[0], cornerRadiusTopLeft=4, cornerRadiusTopRight=4,
                                  binSpacing=2).encode(
        x=alt.X("p_pass:Q", bin=alt.Bin(step=0.05, extent=[0, 1]), title="Predicted chance of passing",
                axis=alt.Axis(format="%")),
        y=alt.Y("count():Q", title="Student-subjects"),
        tooltip=[alt.Tooltip("p_pass:Q", bin=alt.Bin(step=0.05, extent=[0, 1]), title="Chance of passing", format=".0%"),
                 alt.Tooltip("count():Q", title="Student-subjects")],
    )
    rule = alt.Chart(pd.DataFrame({"x": [threshold]})).mark_rule(color=INK, strokeWidth=1).encode(x="x:Q")
    label = alt.Chart(pd.DataFrame({"x": [threshold], "t": ["At-risk threshold"]})).mark_text(
        align="left", dx=4, y=8, color=INK_2, fontSize=11).encode(x="x:Q", text="t:N")
    return _style(alt.layer(bars, rule, label).properties(height=240))


def reason_bars(df: pd.DataFrame) -> alt.Chart:
    bars = alt.Chart(df).mark_bar(color=SERIES[0], cornerRadiusTopRight=4, cornerRadiusBottomRight=4,
                                  height={"band": 0.6}).encode(
        x=alt.X("students:Q", title="At-risk student-subjects where this is the main reason"),
        y=alt.Y("reason:N", sort="-x", title=None, axis=alt.Axis(labelLimit=320)),
        tooltip=[alt.Tooltip("reason:N", title="Main reason"), alt.Tooltip("students:Q", title="Count")],
    )
    return _style(bars.properties(height=max(120, 40 * len(df))))


def question_scatter(df: pd.DataFrame) -> alt.Chart:
    tooltip = [alt.Tooltip("question_id:N", title="Question"),
               alt.Tooltip("difficulty:Q", title="Difficulty", format=".2f"),
               alt.Tooltip("discrimination:Q", title="Discrimination", format=".2f"),
               alt.Tooltip("p_correct:Q", title="Answered correctly", format=".0%"),
               alt.Tooltip("flag_reason:N", title="Flag")]
    ok = alt.Chart(df[~df["flagged"]]).mark_circle(size=80, color=SERIES[0], stroke="white", strokeWidth=2,
                                                    opacity=0.9).encode(
        x=alt.X("difficulty:Q", title="Difficulty (Rasch, 0 = average)"),
        y=alt.Y("discrimination:Q", title="Discrimination"), tooltip=tooltip)
    bad = df[df["flagged"]].copy()
    # Labels sit to the left of the crosses (flagged questions are often the
    # hardest, at the right edge), spread apart vertically.
    bad = _dodge(bad, "discrimination", gap=0.05)
    flagged = alt.Chart(bad).mark_point(shape="cross", filled=True, size=140, color=CRITICAL).encode(
        x="difficulty:Q", y="discrimination:Q", tooltip=tooltip)
    labels = alt.Chart(bad).mark_text(align="right", dx=-12, fontSize=11, color=INK).encode(
        x="difficulty:Q", y="label_y:Q", text="question_id:N")
    zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=AXIS, strokeWidth=1).encode(y="y:Q")
    return _style(alt.layer(zero, ok, flagged, labels).properties(height=320))
