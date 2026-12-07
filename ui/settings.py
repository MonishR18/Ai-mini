"""Settings & Configuration page for StudyPilot."""

from __future__ import annotations

import streamlit as st

from agent.study_agent import StudyPilotAgent
from database.db import DatabaseManager
from database.models import DEFAULT_PRIORITY_WEIGHTS, Student, StudyPreference
from services.subject_service import SubjectService
from utils.sample_data import seed_demo_data


def render_settings_page(
    student: Student,
    db: DatabaseManager,
    agent: StudyPilotAgent,
    subject_service: SubjectService,
) -> None:
    """Render Student Profile, Study Preferences, Priority Weights, and Demo Reset."""
    assert student.id is not None
    st.title("Settings & Configuration")
    st.caption(
        "Configure your student profile, study availability, AI priority scoring weights, "
        "or reset the SQLite database to realistic demonstration data."
    )

    if st.session_state.get("last_adaptation_banner"):
        st.info(st.session_state["last_adaptation_banner"])

    prefs = subject_service.get_preferences(student.id)

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Student Profile")
        with st.form("profile_form"):
            name = st.text_input("Student Name", value=student.name)
            course = st.text_input("Course / Programme", value=student.course)
            semester = st.text_input("Semester", value=student.semester)
            if st.form_submit_button("Update Profile", type="primary"):
                if not name.strip():
                    st.error("Student name cannot be empty.")
                else:
                    subject_service.update_student_profile(
                        student.id, name.strip(), course.strip(), semester.strip()
                    )
                    st.success("Student profile saved.")
                    st.rerun()

    with c2:
        st.subheader("Study Availability & Session Preferences")
        with st.form("prefs_form"):
            daily_hours = st.slider(
                "Available Daily Study Hours",
                min_value=1.0,
                max_value=12.0,
                value=float(prefs.daily_study_hours),
                step=0.5,
            )
            session_mins = st.slider(
                "Preferred Study Session Duration (minutes)",
                min_value=25,
                max_value=120,
                value=int(prefs.session_duration_minutes),
                step=5,
            )
            break_mins = st.slider(
                "Short Break Duration (minutes)",
                min_value=5,
                max_value=30,
                value=int(prefs.break_duration_minutes),
                step=5,
            )
            p_col1, p_col2 = st.columns(2)
            with p_col1:
                start_hour = st.number_input(
                    "Preferred Start Hour (24h)",
                    min_value=5,
                    max_value=21,
                    value=int(prefs.preferred_start_hour),
                )
            with p_col2:
                horizon_days = st.number_input(
                    "Planning Horizon (days)",
                    min_value=1,
                    max_value=14,
                    value=int(prefs.planning_horizon_days),
                )

            if st.form_submit_button("Save Preferences & Adapt Schedule", type="primary"):
                updated_pref = StudyPreference(
                    id=prefs.id,
                    student_id=student.id,
                    daily_study_hours=float(daily_hours),
                    session_duration_minutes=int(session_mins),
                    break_duration_minutes=int(break_mins),
                    preferred_start_hour=int(start_hour),
                    planning_horizon_days=int(horizon_days),
                    priority_weights=prefs.priority_weights,
                )
                _, adapt_res = subject_service.update_preferences(updated_pref, trigger_adaptation=True)
                if adapt_res and adapt_res.adaptation_report:
                    st.session_state["last_adaptation_banner"] = adapt_res.adaptation_report.explanation
                st.success("Preferences saved and AI schedule adapted.")
                st.rerun()

    st.markdown("---")
    st.subheader("Configurable Priority Engine Weights")
    st.caption(
        "Adjust relative importance of each factor. StudyPilot automatically normalizes weights "
        "so they sum to 100% and no single variable dominates unintentionally."
    )

    weights = prefs.priority_weights or dict(DEFAULT_PRIORITY_WEIGHTS)
    with st.form("weights_form"):
        wc1, wc2, wc3 = st.columns(3)
        with wc1:
            w_urg = st.slider("Deadline Urgency", 0.0, 1.0, float(weights.get("urgency", 0.30)), 0.05)
            w_imp = st.slider("Task Importance", 0.0, 1.0, float(weights.get("importance", 0.20)), 0.05)
        with wc2:
            w_diff = st.slider("Difficulty", 0.0, 1.0, float(weights.get("difficulty", 0.15)), 0.05)
            w_eff = st.slider("Remaining Effort", 0.0, 1.0, float(weights.get("effort", 0.10)), 0.05)
        with wc3:
            w_weak = st.slider("Subject Weakness", 0.0, 1.0, float(weights.get("weakness", 0.15)), 0.05)
            w_comp = st.slider("Completion Gap", 0.0, 1.0, float(weights.get("completion_gap", 0.10)), 0.05)

        if st.form_submit_button("Apply Weights & Recalculate Priorities", type="primary"):
            new_weights = {
                "urgency": w_urg,
                "importance": w_imp,
                "difficulty": w_diff,
                "effort": w_eff,
                "weakness": w_weak,
                "completion_gap": w_comp,
            }
            updated_pref = StudyPreference(
                id=prefs.id,
                student_id=student.id,
                daily_study_hours=prefs.daily_study_hours,
                session_duration_minutes=prefs.session_duration_minutes,
                break_duration_minutes=prefs.break_duration_minutes,
                preferred_start_hour=prefs.preferred_start_hour,
                planning_horizon_days=prefs.planning_horizon_days,
                priority_weights=new_weights,
            )
            _, adapt_res = subject_service.update_preferences(updated_pref, trigger_adaptation=True)
            if adapt_res and adapt_res.adaptation_report:
                st.session_state["last_adaptation_banner"] = adapt_res.adaptation_report.explanation
            st.success("Priority weights updated and applied.")
            st.rerun()

    st.markdown("---")
    st.subheader("Demonstration Data Controls")
    dcol1, dcol2 = st.columns([2.5, 1])
    with dcol1:
        st.write(
            "Reset the database to the realistic BTech AI demonstration dataset "
            "(Artificial Intelligence, Machine Learning, Computer Vision, Distributed Systems, DBMS) "
            "and run a fresh AI planning cycle."
        )
    with dcol2:
        if st.button("Reset Demo Data", width="stretch"):
            seed_demo_data(db, agent, reset=True)
            st.session_state["last_adaptation_banner"] = (
                "Database reset to demonstration dataset and initial AI study plan generated."
            )
            st.rerun()
