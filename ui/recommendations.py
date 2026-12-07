"""AI Recommendations page for StudyPilot."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from agent.study_agent import StudyPilotAgent
from database.models import Student


def render_recommendations_page(student: Student, agent: StudyPilotAgent) -> None:
    """Render deterministic, data-backed recommendations and priority explainability."""
    assert student.id is not None
    st.title("AI Recommendations")
    st.caption(
        "Real-time academic guidance derived strictly from your stored tasks, "
        "deadlines, subject performance, and study capacity."
    )

    obs = agent.observe(student_id=student.id)
    priorities = agent.calculate_priorities(obs, persist=False)
    recommendations = agent.recommend_next_action(obs, sessions=obs.sessions)

    # Interactive quick-question selector
    q_titles = [r.question for r in recommendations]
    selected_q = st.selectbox("Ask StudyPilot Agent", q_titles)
    selected_rec = next(r for r in recommendations if r.question == selected_q)

    sev_color = {
        "critical": "#EF4444",
        "warning": "#F59E0B",
        "success": "#22C55E",
        "info": "#38BDF8",
    }.get(selected_rec.severity, "#38BDF8")

    st.markdown(
        f"""
        <div class="sp-card" style="border-left: 5px solid {sev_color};">
            <div class="sp-card-label">Focused Agent Answer</div>
            <div class="sp-card-value" style="font-size:1.3rem;">{selected_rec.headline}</div>
            <div class="sp-card-sub" style="margin-top:0.5rem;">{selected_rec.explanation}</div>
            <div class="sp-card-sub" style="margin-top:0.45rem;color:#7DD3FC;">
                <strong>Recommended Action:</strong> {selected_rec.action_step}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("---")
    st.subheader("All Six Core Advisory Insights")

    col1, col2 = st.columns(2)
    for idx, rec in enumerate(recommendations):
        target_col = col1 if idx % 2 == 0 else col2
        border = {
            "critical": "#EF4444",
            "warning": "#F59E0B",
            "success": "#22C55E",
            "info": "#38BDF8",
        }.get(rec.severity, "#38BDF8")
        with target_col:
            st.markdown(
                f"""
                <div class="sp-card" style="border-left:4px solid {border};min-height:175px;">
                    <div class="sp-card-label">{rec.question}</div>
                    <div style="font-size:1.05rem;font-weight:700;color:#F8FAFC;margin-bottom:0.35rem;">
                        {rec.headline}
                    </div>
                    <div class="sp-card-sub">{rec.explanation}</div>
                    <div class="sp-card-sub" style="color:#93C5FD;">
                        <strong>Action:</strong> {rec.action_step}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("---")
    st.subheader("Explainable Priority Factor Breakdown")
    active_tasks = [t for t in obs.tasks if t.status != "Completed" and t.id in priorities]
    if active_tasks:
        active_tasks.sort(key=lambda t: -priorities[t.id].score)
        task_labels = {
            f"{t.title} ({priorities[t.id].score:.1f}/100 - {priorities[t.id].category})": t
            for t in active_tasks
        }
        chosen_label = st.selectbox("Inspect Task Priority Calculation", list(task_labels.keys()))
        chosen_task = task_labels[chosen_label]
        ev = priorities[chosen_task.id]

        df_contrib = pd.DataFrame(
            [
                {
                    "Factor": k.replace("_", " ").title(),
                    "Normalized Value (0-1)": ev.normalized_factors[k],
                    "Weight": round(agent.priority_engine.weights[k], 3),
                    "Weighted Score Points": ev.weighted_contributions[k],
                }
                for k in ev.weighted_contributions
            ]
        )

        c_chart, c_tbl = st.columns([1.2, 1])
        with c_chart:
            fig = px.bar(
                df_contrib,
                x="Weighted Score Points",
                y="Factor",
                orientation="h",
                color="Weighted Score Points",
                color_continuous_scale="Blues",
                template="plotly_dark",
                title=f"Score Contribution Breakdown (Total: {ev.score:.1f}/100)",
            )
            fig.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(19,29,51,0.55)",
                margin=dict(l=10, r=10, t=40, b=10),
                height=300,
                coloraxis_showscale=False,
            )
            st.plotly_chart(fig, width="stretch")
        with c_tbl:
            st.dataframe(df_contrib, width="stretch", hide_index=True)
    else:
        st.info("No pending tasks to inspect.")
