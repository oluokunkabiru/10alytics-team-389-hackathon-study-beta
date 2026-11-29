"""Shared setup for the analysis notebooks: repo paths and chart style.

Colours match the dashboard (dashboard/charts.py): subjects take the
validated categorical slots 1-3 in a fixed order, the diverging pair is
red / grey / blue, and status red is kept for "needs attention".
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PROCESSED = ROOT / "data" / "processed"
SYNTHETIC = ROOT / "data" / "synthetic"

SUBJECTS = {"AGR": "Agricultural Science", "BIO": "Biology", "GEO": "Geography"}
SUBJECT_COLOR = {"AGR": "#257de0", "BIO": "#f47230", "GEO": "#00b894"}
BLUE, GREY, RED = "#257de0", "#efefef", "#ec4647"
CRITICAL = "#dc3c3d"
INK, INK_2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"

plt.rcParams.update({
    "figure.dpi": 110,
    "figure.figsize": (8, 4),
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": AXIS,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "axes.axisbelow": True,
    "axes.labelcolor": INK_2,
    "axes.titlecolor": INK,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "xtick.color": INK_2,
    "ytick.color": INK_2,
    "lines.linewidth": 2,
    "legend.frameon": False,
    "font.size": 10,
})


def require_processed() -> None:
    if not (PROCESSED / "attempts_clean.csv").exists():
        raise SystemExit(
            "data/processed/ is empty. Run, from the repo root:\n"
            "  python -m src.synthetic.generate --seed 42\n"
            "  python -m src.pipeline.run\n"
            "  python -m src.models.train")
