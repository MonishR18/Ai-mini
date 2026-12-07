"""Dashboard page for StudyPilot."""

from __future__ import annotations

from datetime import datetime
import plotly.express as px
import streamlit as st

from agent.study_agent import StudyPilotAgent
from database.models import Student
from services.analytics_service import AnalyticsService
from services.subject_service import SubjectService
from services.task_service import TaskService
from ui.styles import priority_badge_html, render_kpi_card
from utils.helpers import days_until, hours_until


def render_dashboard(
    student: Student,
    agent: StudyPilotAgent,
    task_service: TaskService,
    subject_service: SubjectService,
    analytics_service: AnalyticsService,
) -> None:
    """Render the main StudyPilot overview dashboard."""
    assert student.id is not None
    hour = datetime.now().hour
    greeting = "Good morning" if hour < 12 else ("Good afternoon" if hour < 17 else "Good evening")

    header_col1, header_col2 = st.columns([3, 1])
    with header_col1:
        st.title(f"{greeting}, {student.name}")
        st.caption(f"{student.course} • {student.semester} • Autonomous AI Study Assistant")
    with header_col2:
        if st.button("Run AI Agent Cycle", type="primary", width="stretch"):
            res = agent.execute_action(trigger_event="dashboard_manual_run", student_id=student.id)
            st.session_state["last_adaptation_banner"] = (
                f"Cycle {res.cycle_id} completed: prioritised {len(res.priorities)} tasks "
                f"and scheduled {len(res.schedule.sessions)} sessions."
            )
            st.rerun()

    if st.session_state.get("last_adaptation_banner"):
        st.info(st.session_state["last_adaptation_banner"])

    metrics = analytics_service.get_dashboard_metrics(student.id)
    obs = agent.observe(student_id=student.id)
    analysis = agent.analyse_state(obs)
    recommendations = agent.recommend_next_action(obs, sessions=obs.sessions)
    explanation = agent.explain_decision(student.id)

    # Top KPI cards
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            "Today's Study Target",
            f"{metrics['today_planned_hours']:.1f}h / {metrics['today_target_hours']:.1f}h",
            f"{metrics['today_completed_hours']:.1f}h completed today",
            accent=True,
        )
    with c2:
        render_kpi_card(
            "Overall Progress",
            f"{metrics['completion_pct']:.0f}%",
            f"{metrics['completed_tasks']}/{metrics['total_tasks']} tasks done",
        )
    with c3:
        render_kpi_card(
            "Workload & Overdue",
            analysis.workload_status,
            f"{metrics['overdue_count']} overdue • {analysis.total_remaining_hours:.1f}h pending",
        )
    with c4:
        render_kpi_card(
            "Agent Status",
            explanation.get("agent_status", "Ready"),
            f"Cycle: {explanation.get('last_cycle_id') or 'Pending'}",
            accent=True,
        )

    st.markdown("---")

    # Next Recommended Task + Agent Rationale
    left_col, right_col = st.columns([1.4, 1])

    with left_col:
        st.subheader("Next Recommended Task")
        active_tasks = [t for t in obs.tasks if t.status != "Completed"]
        if active_tasks:
            top_task = sorted(active_tasks, key=lambda t: (-t.priority_score, hours_until(t.deadline)))[0]
            subj = obs.subjects_by_id.get(top_task.subject_id)
            subj_name = subj.name if subj else "General"
            badge = priority_badge_html(top_task.priority_category)
            st.markdown(
                f"""
                <div class="sp-card sp-card-accent">
                    <div class="sp-card-label">Top AI Priority • {subj_name}</div>
                    <div class="sp-card-value" style="font-size:1.25rem;">
                        {top_task.title} &nbsp;{badge}
                    </div>
                    <div class="sp-card-sub">
                        <strong>Score:</strong> {top_task.priority_score:.1f}/100 &nbsp;|&nbsp;
                        <strong>Remaining:</strong> {top_task.remaining_hours:.1f}h &nbsp;|&nbsp;
                        <strong>Deadline:</strong> {top_task.deadline[:16].replace('T', ' ')}
                    </div>
                    <div class="sp-card-sub" style="margin-top:0.5rem;">
                        <strong>Why:</strong> {top_task.priority_reason}
                    </div>
                    <div class="sp-card-sub">
                        <strong>Next Step:</strong> {top_task.recommended_action}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            b1, b2 = st.columns(2)
            with b1:
                if top_task.id is not None and st.button(
                    "Mark Top Task Completed & Adapt",
                    key="dash_complete_top",
                    width="stretch",
                ):
                    _, adapt_res = task_service.complete_task(top_task.id, trigger_adaptation=True)
                    if adapt_res and adapt_res.adaptation_report:
                        st.session_state["last_adaptation_banner"] = adapt_res.adaptation_report.explanation
                    st.rerun()
            with b2:
                if st.button("Open AI Study Planner", key="dash_goto_planner", width="stretch"):
                    st.session_state["nav_page"] = "AI Study Planner"
                    st.rerun()
        else:
            st.success("All tasks are completed! Add new coursework in Academic Tasks.")

        # Priority tasks table
        st.subheader("Top Priority Queue")
        if active_tasks:
            top_five = sorted(active_tasks, key=lambda t: -t.priority_score)[:5]
            rows = []
            for t in top_five:
                subj = obs.subjects_by_id.get(t.subject_id)
                rows.append(
                    {
                        "Task": t.title,
                        "Subject": subj.name if subj else "General",
                        "Category": t.priority_category,
                        "Score": round(t.priority_score, 1),
                        "Left (h)": t.remaining_hours,
                        "Deadline": t.deadline[:10],
                    }
                )
            st.dataframe(rows, width="stretch", hide_index=True)
        else:
            st.info("No pending priority tasks.")

    with right_col:
        st.subheader("Upcoming Examinations")
        exams = analysis.upcoming_exams
        if exams:
            for ex in exams[:5]:
                days_left = ex["days_remaining"]
                urgency_lbl = "Critical" if days_left <= 5 else ("High" if days_left <= 10 else "Medium")
                badge = priority_badge_html(urgency_lbl)
                st.markdown(
                    f"""
                    <div class="sp-card">
                        <div style="display:flex;justify-content:space-between;align-items:center;">
                            <strong>{ex['subject']}</strong>
                            {badge}
                        </div>
                        <div class="sp-card-sub">
                            Exam Date: {ex['exam_date']} ({days_left} day(s) left) • Perf: {ex['performance_score']:.0f}%
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            st.info("No upcoming examination dates configured.")

        st.subheader("Agent Advisory Snapshot")
        for rec in recommendations[1:4]:
            st.markdown(
                f"""
                <div class="sp-card">
                    <div class="sp-card-label">{rec.question}</div>
                    <div style="font-weight:600;color:#F8FAFC;">{rec.headline}</div>
                    <div class="sp-card-sub">{rec.action_step}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("---")
    st.subheader("Weekly Planned vs Completed Study Hours")
    weekly_df = analytics_service.get_weekly_study_hours_df(student.id)
    if not weekly_df.empty:
        melted = weekly_df.melt(
            id_vars=["Day"],
            value_vars=["Planned Hours", "Completed Hours"],
            var_name="Metric",
            value_name="Hours",
        )
        fig = px.bar(
            melted,
            x="Day",
            y="Hours",
            color="Metric",
            barmode="group",
            color_discrete_map={"Planned Hours": "#38BDF8", "Completed Hours": "#22C55E"},
            template="plotly_dark",
        )
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(19,29,51,0.55)",
            margin=dict(l=10, r=10, t=20, b=10),
            height=300,
        )
        st.plotly_chart(fig, width="stretch")
