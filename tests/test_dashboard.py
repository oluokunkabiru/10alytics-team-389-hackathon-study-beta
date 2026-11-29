"""Smoke test: every dashboard page renders without an exception."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["This week", "Topic heatmap", "At-risk students", "Question bank", "Impact"]

pytestmark = pytest.mark.skipif(
    not (ROOT / "data/processed/readiness_scores.csv").exists(),
    reason="run the pipeline and training first (README Section 10)",
)


@pytest.mark.parametrize("page", PAGES)
def test_page_renders(page):
    at = AppTest.from_file(str(ROOT / "dashboard/app.py"), default_timeout=180)
    at.run()
    at.sidebar.radio[1].set_value(page).run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.title[0].value == page
