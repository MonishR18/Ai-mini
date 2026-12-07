"""Progress Analytics page with Plotly visualizations for StudyPilot."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from database.models import Student
from services.analytics_service import AnalyticsService
from ui.styles import render_kpi_card


def render_analytics_page(student: Student, analytics_service: AnalyticsService) -> None:
    """Render comprehensive academic progress charts computed from live SQLite data."""
    assert student.id is not None
    st.title("Progress Analytics")
    st.caption("Visual diagnostics of task completion, subject progress, weekly study hours, and deadlines.")

    metrics = analytics_service.get_dashboard_metrics(student.id)
    subj_df = analytics_service.get_subject_progress_df(student.id)
    weekly_df = analytics_service.get_weekly_study_hours_df(student.id)
    deadlines_df = analytics_service.get_upcoming_deadlines_df(student.id)

    # Top KPI strip
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            "Overall Completion",
            f"{metrics['completion_pct']:.1f}%",
            f"{metrics['completed_tasks']} of {metrics['total_tasks']} tasks",
            accent=True,
        )
    with k2:
        render_kpi_card(
            "Effort Progress",
            f"{metrics['effort_completion_pct']:.1f}%",
            f"{metrics['total_completed_hours']:.1f}h / {metrics['total_estimated_hours']:.1f}h",
        )
    with k3:
        render_kpi_card(
            "Overdue Tasks",
            str(metrics["overdue_count"]),
            f"{metrics['pending_tasks']} total pending tasks",
        )
    with k4:
        render_kpi_card(
            "Study Consistency",
            f"{metrics['consistency_pct']:.1f}%",
            "Session & task adherence",
            accent=True,
        )

    st.markdown("---")
    c1, c2 = st.columns(2)

    with c1:
        st.subheader("Completed vs Pending Tasks")
        fig_donut = go.Figure(
            data=[
                go.Pie(
                    labels=["Completed", "Pending (On Time)", "Overdue"],
                    values=[
                        metrics["completed_tasks"],
                        max(0, metrics["pending_tasks"] - metrics["overdue_count"]),
                        metrics["overdue_count"],
                    ],
                    hole=0.55,
                    marker=dict(colors=["#22C55E", "#38BDF8", "#EF4444"]),
                )
            ]
        )
        fig_donut.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            margin=dict(l=10, r=10, t=20, b=10),
            height=320,
        )
        st.plotly_chart(fig_donut, width="stretch")

    with c2:
        st.subheader("Weekly Planned vs Completed Hours")
        if not weekly_df.empty:
            melted = weekly_df.melt(
                id_vars=["Day"],
                value_vars=["Planned Hours", "Completed Hours"],
                var_name="Type",
                value_name="Hours",
            )
            fig_weekly = px.bar(
                melted,
                x="Day",
                y="Hours",
                color="Type",
                barmode="group",
                color_discrete_map={"Planned Hours": "#38BDF8", "Completed Hours": "#22C55E"},
                template="plotly_dark",
            )
            fig_weekly.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(19,29,51,0.55)",
                margin=dict(l=10, r=10, t=20, b=10),
                height=320,
            )
            st.plotly_chart(fig_weekly, width="stretch")
        else:
            st.info("No study sessions scheduled for this week yet.")

    st.markdown("---")
    st.subheader("Subject-wise Progress & Remaining Workload")
    if not subj_df.empty:
        sc1, sc2 = st.columns([1.2, 1])
        with sc1:
            fig_subj = px.bar(
                subj_df,
                x="Subject",
                y=["Completed Hours", "Remaining Hours"],
                barmode="stack",
                color_discrete_map={"Completed Hours": "#22C55E", "Remaining Hours": "#F59E0B"},
                template="plotly_dark",
                title="Hours Completed vs Remaining by Subject",
            )
            fig_subj.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(19,29,51,0.55)",
                margin=dict(l=10, r=10, t=40, b=10),
                height=330,
            )
            st.plotly_chart(fig_subj, width="stretch")
        with sc2:
            fig_perf = px.bar(
                subj_df,
                x="Performance (%)",
                y="Subject",
                orientation="h",
                color="Weak Subject",
                color_discrete_map={"Yes": "#EF4444", "No": "#38BDF8"},
                template="plotly_dark",
                title="Subject Performance & Weakness Indicator",
            )
            fig_perf.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(19,29,51,0.55)",
                margin=dict(l=10, r=10, t=40, b=10),
                height=330,
                xaxis=dict(range=[0, 100]),
            )
            st.plotly_chart(fig_perf, width="stretch")

        st.dataframe(subj_df, width="stretch", hide_index=True)
    else:
        st.info("Add subjects to view subject-level analytics.")

    st.markdown("---")
    st.subheader("Upcoming Deadlines & Overdue Monitor")
    if not deadlines_df.empty:
        st.dataframe(deadlines_df, width="stretch", hide_index=True)
    else:
        st.success("No pending or overdue deadlines!")
