"""UI smoke tests verifying all 8 StudyPilot Streamlit pages render cleanly."""

from __future__ import annotations

from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_all_eight_pages_render_without_exceptions(tmp_path, monkeypatch):
    db_file = tmp_path / "ui_test.db"
    monkeypatch.setenv("STUDYPILOT_DB_PATH", str(db_file))

    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=20)
    at.run()
    assert not at.exception, f"Initial load exception: {at.exception}"

    pages = [
        "Dashboard",
        "My Subjects",
        "Academic Tasks",
        "AI Study Planner",
        "AI Recommendations",
        "Progress Analytics",
        "Agent Decision History",
        "Settings",
    ]
    for page_name in pages:
        at.sidebar.radio(key="sidebar_nav_radio").set_value(page_name).run()
        assert not at.exception, f"Exception on page {page_name}: {at.exception}"
