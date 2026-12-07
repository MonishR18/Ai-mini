"""Custom CSS styling and UI helper components for StudyPilot."""

from __future__ import annotations

import html
import streamlit as st


CUSTOM_CSS = """
<style>
    /* Global layout & typography refinements */
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
        max-width: 1320px;
    }

    /* Dark navy metric & content cards */
    .sp-card {
        background: linear-gradient(145deg, #131D33 0%, #0F172A 100%);
        border: 1px solid rgba(148, 163, 184, 0.16);
        border-radius: 12px;
        padding: 1.05rem 1.2rem;
        margin-bottom: 0.85rem;
        box-shadow: 0 4px 16px rgba(2, 6, 23, 0.35);
    }

    .sp-card-accent {
        border-left: 4px solid #38BDF8;
    }

    .sp-card-label {
        font-size: 0.78rem;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #94A3B8;
        margin-bottom: 0.25rem;
        font-weight: 600;
    }

    .sp-card-value {
        font-size: 1.55rem;
        font-weight: 700;
        color: #F8FAFC;
        line-height: 1.25;
    }

    .sp-card-sub {
        font-size: 0.84rem;
        color: #CBD5E1;
        margin-top: 0.35rem;
    }

    /* Priority & status badges */
    .sp-badge {
        display: inline-block;
        padding: 0.18rem 0.58rem;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 700;
        letter-spacing: 0.03em;
    }
    .sp-badge-critical {
        background: rgba(239, 68, 68, 0.18);
        color: #FCA5A5;
        border: 1px solid rgba(239, 68, 68, 0.45);
    }
    .sp-badge-high {
        background: rgba(245, 158, 11, 0.18);
        color: #FCD34D;
        border: 1px solid rgba(245, 158, 11, 0.45);
    }
    .sp-badge-medium {
        background: rgba(56, 189, 248, 0.16);
        color: #7DD3FC;
        border: 1px solid rgba(56, 189, 248, 0.4);
    }
    .sp-badge-low {
        background: rgba(34, 197, 94, 0.16);
        color: #86EFAC;
        border: 1px solid rgba(34, 197, 94, 0.4);
    }

    /* Agent cycle pills */
    .sp-cycle-step {
        background: #131D33;
        border: 1px solid rgba(56, 189, 248, 0.28);
        border-radius: 10px;
        padding: 0.7rem 0.85rem;
        text-align: center;
        height: 100%;
    }
    .sp-cycle-title {
        font-size: 0.74rem;
        font-weight: 700;
        letter-spacing: 0.06em;
        color: #38BDF8;
        text-transform: uppercase;
    }
    .sp-cycle-desc {
        font-size: 0.80rem;
        color: #CBD5E1;
        margin-top: 0.25rem;
    }

    /* Sidebar polish */
    section[data-testid="stSidebar"] {
        background-color: #0D1526;
        border-right: 1px solid rgba(148, 163, 184, 0.14);
    }
</style>
"""


def inject_custom_css() -> None:
    """Apply global StudyPilot styling."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def priority_badge_html(category: str) -> str:
    """Return an HTML pill badge for a priority category."""
    safe_cat = html.escape(category or "Medium")
    cls_map = {
        "Critical": "sp-badge-critical",
        "High": "sp-badge-high",
        "Medium": "sp-badge-medium",
        "Low": "sp-badge-low",
    }
    css_cls = cls_map.get(category, "sp-badge-medium")
    return f'<span class="sp-badge {css_cls}">{safe_cat}</span>'


def render_kpi_card(label: str, value: str, subtitle: str = "", accent: bool = False) -> None:
    """Render a clean KPI summary card."""
    accent_cls = " sp-card-accent" if accent else ""
    safe_label = html.escape(label)
    safe_value = html.escape(value)
    safe_sub = html.escape(subtitle)
    sub_html = f'<div class="sp-card-sub">{safe_sub}</div>' if safe_sub else ""
    st.markdown(
        f"""
        <div class="sp-card{accent_cls}">
            <div class="sp-card-label">{safe_label}</div>
            <div class="sp-card-value">{safe_value}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )
