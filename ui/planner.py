"""AI Study Planner page — the central autonomous planning hub of StudyPilot."""

from __future__ import annotations

from collections import defaultdict
import streamlit as st

from agent.study_agent import StudyPilotAgent
from database.db import DatabaseManager
from database.models import Student
from services.task_service import TaskService
from ui.styles import priority_badge_html


def render_planner_page(
    student: Student,
    db: DatabaseManager,
    agent: StudyPilotAgent,
    task_service: TaskService,
) -> None:
    """Render the central AI Study Planner with agent loop visibility & live rescheduling."""
    assert student.id is not None

    head_col, btn_col = st.columns([3, 1.2])
    with head_col:
        st.title("AI Study Planner")
        st.caption(
            "Autonomous study schedule generator powered by the Perception -> Analysis -> "
            "Decision -> Action -> Feedback -> Adaptation cycle."
        )
    with btn_col:
        if st.button("Generate / Refresh Study Plan", type="primary", width="stretch"):
            res = agent.execute_action(trigger_event="planner_generate_click", student_id=student.id)
            st.session_state["last_adaptation_banner"] = (
                f"AI Planner generated {len(res.schedule.sessions)} sessions "
                f"({res.schedule.total_planned_hours:.1f}h) in cycle {res.cycle_id}."
            )
            st.rerun()

    if st.session_state.get("last_adaptation_banner"):
        st.info(st.session_state["last_adaptation_banner"])

    # Live Agent Cycle Indicator
    st.markdown("#### Intelligent Agent Cycle")
    cycle_cols = st.columns(6)
    steps = [
        ("1. Perception", "Reads tasks, exams, deadlines & hours"),
        ("2. Analysis", "Detects urgency, weak subjects & overload"),
        ("3. Decision", "Weighted normalized priority scoring"),
        ("4. Action", "Builds balanced daily study sessions"),
        ("5. Feedback", "Tracks completions & missed deadlines"),
        ("6. Adaptation", "Re-scores & regenerates schedule"),
    ]
    for col, (title, desc) in zip(cycle_cols, steps):
        with col:
            st.markdown(
                f"""
                <div class="sp-cycle-step">
                    <div class="sp-cycle-title">{title}</div>
                    <div class="sp-cycle-desc">{desc}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("")
    obs = agent.observe(student_id=student.id)
    analysis = agent.analyse_state(obs)
    schedule_preview = agent.scheduling_engine.generate_schedule(
        student_id=student.id,
        tasks=obs.tasks,
        subjects_by_id=obs.subjects_by_id,
        preferences=obs.preferences,
        start_date=obs.observed_at.date(),
        reference_time=obs.observed_at,
    )

    persisted_sessions = db.list_study_sessions(student.id)
    tasks_by_id = {t.id: t for t in obs.tasks if t.id is not None}

    # Agent State & Schedule Explanation Box
    exp_col1, exp_col2 = st.columns([1.4, 1])
    with exp_col1:
        st.markdown(
            f"""
            <div class="sp-card sp-card-accent">
                <div class="sp-card-label">AI Schedule Rationale</div>
                <div class="sp-card-sub" style="font-size:0.95rem;color:#F8FAFC;">
                    {schedule_preview.explanation}
                </div>
                <div class="sp-card-sub" style="margin-top:0.45rem;">
                    <strong>State Analysis:</strong> {analysis.summary_text}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with exp_col2:
        st.markdown(
            f"""
            <div class="sp-card">
                <div class="sp-card-label">Planner Constraints</div>
                <div class="sp-card-sub">
                    Daily Capacity: <strong>{obs.preferences.daily_study_hours:.1f}h/day</strong><br/>
                    Focus Block: <strong>{obs.preferences.session_duration_minutes} mins</strong> &nbsp;|&nbsp;
                    Short Break: <strong>{obs.preferences.break_duration_minutes} mins</strong><br/>
                    Planning Horizon: <strong>{obs.preferences.planning_horizon_days} days</strong> &nbsp;|&nbsp;
                    Start Hour: <strong>{obs.preferences.preferred_start_hour:02d}:00</strong>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if schedule_preview.unallocated_tasks:
        st.warning(
            f"{len(schedule_preview.unallocated_tasks)} task(s) exceed the current "
            f"{obs.preferences.planning_horizon_days}-day study capacity. Consider raising daily hours in Settings."
        )

    if not persisted_sessions:
        st.warning("No study sessions saved yet. Click 'Generate / Refresh Study Plan' above.")
        return

    # Group persisted sessions by date
    sessions_by_day = defaultdict(list)
    for s in persisted_sessions:
        sessions_by_day[s.scheduled_date].append(s)

    st.subheader("Personalized Study Schedule")
    for day_str in sorted(sessions_by_day.keys()):
        day_list = sessions_by_day[day_str]
        planned_mins = sum(s.duration_minutes for s in day_list if s.session_status != "Skipped")
        hard_count = sum(
            1
            for s in day_list
            if s.task_id in tasks_by_id and tasks_by_id[s.task_id].difficulty >= 4
        )
        with st.expander(
            f"{day_str} — {len(day_list)} session(s) • {planned_mins / 60.0:.1f}h study • "
            f"{hard_count} high-difficulty block(s)",
            expanded=(day_str == obs.observed_at.date().isoformat()),
        ):
            for s in day_list:
                t = tasks_by_id.get(s.task_id)
                subj = obs.subjects_by_id.get(s.subject_id)
                task_title = t.title if t else f"Task #{s.task_id}"
                subj_name = subj.name if subj else "General"
                cat = t.priority_category if t else "Medium"
                badge = priority_badge_html(cat)

                sc1, sc2, sc3 = st.columns([3.2, 1, 1])
                with sc1:
                    break_note = f" + {s.break_minutes}m break" if s.break_minutes > 0 else ""
                    st.markdown(
                        f"""
                        <div class="sp-card" style="margin-bottom:0.4rem;">
                            <div style="display:flex;justify-content:space-between;align-items:center;">
                                <strong>{s.start_time} – {s.end_time} &nbsp;|&nbsp; {task_title}</strong>
                                <span>{badge} &nbsp; <small style="color:#94A3B8;">[{s.session_status}]</small></span>
                            </div>
                            <div class="sp-card-sub">
                                Subject: <strong>{subj_name}</strong> • Duration: {s.duration_minutes}m{break_note}<br/>
                                <em>Why scheduled here:</em> {s.rationale}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with sc2:
                    if s.id is not None and s.session_status == "Planned":
                        if st.button("Complete Session", key=f"sess_done_{s.id}", width="stretch"):
                            db.update_session_status(s.id, "Completed")
                            if t and t.id is not None:
                                new_completed_hrs = min(
                                    t.estimated_hours,
                                    round(t.completed_hours + s.duration_minutes / 60.0, 2),
                                )
                                _, adapt_res = task_service.update_task_progress(
                                    t.id,
                                    completed_hours=new_completed_hrs,
                                    trigger_adaptation=True,
                                )
                                if adapt_res and adapt_res.adaptation_report:
                                    st.session_state["last_adaptation_banner"] = (
                                        adapt_res.adaptation_report.explanation
                                    )
                            st.rerun()
                with sc3:
                    if s.id is not None and s.session_status == "Planned":
                        if st.button("Skip & Replan", key=f"sess_skip_{s.id}", width="stretch"):
                            db.update_session_status(s.id, "Skipped")
                            adapt_res = agent.receive_feedback(
                                event_type="manual_replan",
                                feedback_summary=f"Skipped planned session for '{task_title}' on {s.scheduled_date}.",
                                student_id=student.id,
                            )
                            if adapt_res.adaptation_report:
                                st.session_state["last_adaptation_banner"] = adapt_res.adaptation_report.explanation
                            st.rerun()
