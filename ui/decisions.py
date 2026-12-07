"""Agent Decision History page for StudyPilot (Explainable AI & Viva Log)."""

from __future__ import annotations

import streamlit as st

from agent.study_agent import StudyPilotAgent
from database.models import Student


def render_decisions_page(student: Student, agent: StudyPilotAgent) -> None:
    """Display explainable Perception-Analysis-Decision-Action-Adaptation history."""
    assert student.id is not None

    h1, h2 = st.columns([3, 1.2])
    with h1:
        st.title("Agent Decision History")
        st.caption(
            "Auditable trace of every intelligent agent cycle: what StudyPilot observed, "
            "how it analysed state, why it chose an action, and how feedback triggered adaptation."
        )
    with h2:
        if st.button("Run New Reasoning Cycle", type="primary", width="stretch"):
            res = agent.execute_action(trigger_event="manual_viva_inspection", student_id=student.id)
            st.success(f"Logged new cycle {res.cycle_id}.")
            st.rerun()

    explanation = agent.explain_decision(student.id)
    st.markdown(
        f"""
        <div class="sp-card sp-card-accent">
            <div class="sp-card-label">Latest Agent Internal State</div>
            <div class="sp-card-value" style="font-size:1.2rem;">
                Status: {explanation.get('agent_status', 'Ready')} &nbsp;|&nbsp;
                Latest Cycle: {explanation.get('last_cycle_id') or 'N/A'}
            </div>
            <div class="sp-card-sub">
                <strong>Latest Decision:</strong> {explanation.get('decision_made', 'None')}<br/>
                <strong>State Analysis:</strong> {explanation.get('state_analysis', 'N/A')}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    records = agent.decision_logger.get_history(student.id, limit=50)
    if not records:
        st.info("No decision logs recorded yet. Run an AI planning cycle to populate history.")
        return

    only_adapted = st.checkbox("Show Feedback & Adaptation Cycles Only", value=False)
    filtered = [r for r in records if not only_adapted or r.adaptation_applied]

    st.subheader(f"Decision Log Entries ({len(filtered)})")
    for idx, rec in enumerate(filtered):
        adapt_tag = "ADAPTED" if rec.adaptation_applied else "PLANNED"
        badge_cls = "sp-badge-high" if rec.adaptation_applied else "sp-badge-medium"
        with st.expander(
            f"[{rec.cycle_id}] {rec.trigger_event} • {rec.created_at.replace('T', ' ')} ({adapt_tag})",
            expanded=(idx < 2),
        ):
            st.markdown(
                f'<span class="sp-badge {badge_cls}">{adapt_tag}</span> &nbsp; '
                f'<strong>Trigger:</strong> <code>{rec.trigger_event}</code>',
                unsafe_allow_html=True,
            )
            st.markdown(f"**1. Perception (Observed):** {rec.observation_summary}")
            st.markdown(f"**2. State Analysis:** {rec.state_analysis}")
            st.markdown(f"**3. Decision Made:** {rec.decision_made}")
            st.markdown(f"**4. Reasoning:** {rec.reasoning}")
            st.markdown(f"**5. Action Performed:** {rec.action_taken}")
            if rec.feedback_received or rec.adaptation_applied:
                st.markdown(f"**6. Feedback Received:** {rec.feedback_received or 'N/A'}")
                st.info(f"**Adaptation Outcome:** {rec.adaptation_details}")
