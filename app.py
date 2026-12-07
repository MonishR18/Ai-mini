"""StudyPilot — Intelligent AI-Based Student Study Planner Agent.

Main Streamlit application entrypoint wiring SQLite persistence, the
autonomous StudyPilotAgent, business services, and the 8-page dashboard UI.
"""

from __future__ import annotations

import streamlit as st

from agent.study_agent import StudyPilotAgent
from database.db import DatabaseManager
from services.analytics_service import AnalyticsService
from services.subject_service import SubjectService
from services.task_service import TaskService
from ui.analytics import render_analytics_page
from ui.dashboard import render_dashboard
from ui.decisions import render_decisions_page
from ui.planner import render_planner_page
from ui.recommendations import render_recommendations_page
from ui.settings import render_settings_page
from ui.styles import inject_custom_css
from ui.subjects import render_subjects_page
from ui.tasks import render_tasks_page
from utils.sample_data import seed_demo_data


PAGES = [
    "Dashboard",
    "My Subjects",
    "Academic Tasks",
    "AI Study Planner",
    "AI Recommendations",
    "Progress Analytics",
    "Agent Decision History",
    "Settings",
]


def _get_runtime() -> tuple[
    DatabaseManager,
    StudyPilotAgent,
    TaskService,
    SubjectService,
    AnalyticsService,
]:
    """Initialize and cache database, agent, and service instances in session state."""
    if "db" not in st.session_state:
        st.session_state["db"] = DatabaseManager()
    db: DatabaseManager = st.session_state["db"]

    if "agent" not in st.session_state:
        st.session_state["agent"] = StudyPilotAgent(db)
    agent: StudyPilotAgent = st.session_state["agent"]

    # Seed realistic demo data if database is empty on first launch
    if db.get_primary_student() is None:
        seed_demo_data(db, agent, reset=False)

    task_service = TaskService(db, agent)
    subject_service = SubjectService(db, agent)
    analytics_service = AnalyticsService(db)
    return db, agent, task_service, subject_service, analytics_service


def main() -> None:
    st.set_page_config(
        page_title="StudyPilot • AI Study Planner Agent",
        page_icon="🎓",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_custom_css()

    db, agent, task_service, subject_service, analytics_service = _get_runtime()
    student = subject_service.get_or_create_default_student()
    assert student.id is not None

    if "nav_page" not in st.session_state:
        st.session_state["nav_page"] = "AI Study Planner"

    with st.sidebar:
        st.markdown("## StudyPilot AI")
        st.caption("BTAM531 • Intelligent Study Planner Agent")
        st.markdown("---")

        selected_page = st.radio(
            "Navigation",
            PAGES,
            index=PAGES.index(st.session_state["nav_page"])
            if st.session_state["nav_page"] in PAGES
            else 0,
            key="sidebar_nav_radio",
        )
        st.session_state["nav_page"] = selected_page

        st.markdown("---")
        expl = agent.explain_decision(student.id)
        st.markdown("**Student Profile**")
        st.write(f"{student.name} ({student.semester})")
        st.markdown("**Agent Status**")
        st.success(f"{expl.get('agent_status', 'Ready')} • {expl.get('last_cycle_id') or 'Initialized'}")

    page = st.session_state["nav_page"]
    if page == "Dashboard":
        render_dashboard(student, agent, task_service, subject_service, analytics_service)
    elif page == "My Subjects":
        render_subjects_page(student, subject_service)
    elif page == "Academic Tasks":
        render_tasks_page(student, task_service, subject_service)
    elif page == "AI Study Planner":
        render_planner_page(student, db, agent, task_service)
    elif page == "AI Recommendations":
        render_recommendations_page(student, agent)
    elif page == "Progress Analytics":
        render_analytics_page(student, analytics_service)
    elif page == "Agent Decision History":
        render_decisions_page(student, agent)
    elif page == "Settings":
        render_settings_page(student, db, agent, subject_service)


if __name__ == "__main__":
    main()
