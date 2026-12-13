import html
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import streamlit as st

STATUS_STYLE_MAP: Dict[str, str] = {
    "Open": "status-open",
    "In Progress": "status-in-progress",
    "Pending": "status-pending",
    "Resolved": "status-resolved",
    "Closed": "status-closed",
}

STATUS_COLOR_MAP: Dict[str, str] = {
    "Open": "#2563EB",
    "In Progress": "#D97706",
    "Pending": "#9333EA",
    "Resolved": "#10B981",
    "Closed": "#64748B",
}

TIMELINE_STAGES: List[str] = [
    "Open",
    "In Progress",
    "Pending",
    "Resolved",
    "Closed",
]


def inject_custom_css(css_filename: str = "styles.css") -> None:
    """Load and inject the external SaaS stylesheet into the Streamlit app."""
    css_path = Path(__file__).resolve().parent / css_filename
    if css_path.exists():
        css_content = css_path.read_text(encoding="utf-8")
        st.markdown(f"<style>{css_content}</style>", unsafe_allow_html=True)


def render_sidebar_brand() -> None:
    """Render the SaaS brand header in the sidebar."""
    st.sidebar.markdown(
        """
        <div class="sidebar-brand">
            <div class="sidebar-logo">AI</div>
            <div>
                <div class="sidebar-brand-title">SupportDesk AI</div>
                <div class="sidebar-brand-sub">Ticket Management</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(
    title: str,
    subtitle: str,
    badge: Optional[str] = None,
) -> None:
    """Render a clean SaaS page header banner."""
    safe_title = html.escape(title)
    safe_subtitle = html.escape(subtitle)
    badge_html = (
        f'<div class="saas-header-badge">{html.escape(badge)}</div>'
        if badge
        else ""
    )
    st.markdown(
        f"""
        <div class="saas-page-header">
            <div>
                <h1 class="saas-page-title">{safe_title}</h1>
                <p class="saas-page-subtitle">{safe_subtitle}</p>
            </div>
            {badge_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_welcome_card() -> None:
    """Render the customer portal welcome card."""
    st.markdown(
        """
        <div class="welcome-card">
            <div style="font-size:0.95rem;font-weight:600;color:#0F172A;">
                How our AI Support Assistant works
            </div>
            <div class="welcome-grid">
                <div class="welcome-pill">
                    <div class="welcome-pill-title">1. Describe Your Issue</div>
                    <div class="welcome-pill-desc">Share your problem in plain language—no long forms required.</div>
                </div>
                <div class="welcome-pill">
                    <div class="welcome-pill-title">2. Quick Clarification</div>
                    <div class="welcome-pill-desc">Our AI asks any needed follow-up questions to capture key details.</div>
                </div>
                <div class="welcome-pill">
                    <div class="welcome-pill-title">3. Instant Ticket ID</div>
                    <div class="welcome-pill-desc">Receive a unique tracking ID immediately once your ticket is logged.</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_ticket_confirmation_banner(ticket_id: str) -> None:
    """Render a prominent confirmation banner for a newly created ticket."""
    safe_id = html.escape(ticket_id)
    st.markdown(
        f"""
        <div class="ticket-confirm-banner">
            <div>
                <div class="ticket-confirm-label">Support Ticket Created Successfully</div>
                <div class="ticket-confirm-sub">Save this ID to track your ticket status anytime in the Track My Ticket tab.</div>
            </div>
            <div class="ticket-id-chip">{safe_id}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_badge_html(status: str) -> str:
    """Return HTML for a semantic status pill badge."""
    css_class = STATUS_STYLE_MAP.get(status, "status-closed")
    safe_status = html.escape(status)
    return (
        f'<span class="status-badge {css_class}">'
        f'<span class="status-dot"></span>{safe_status}'
        f"</span>"
    )


def category_badge_html(category: str) -> str:
    """Return HTML for a category pill badge."""
    return f'<span class="category-badge">{html.escape(category)}</span>'


def render_ticket_progress_stepper(current_status: str) -> None:
    """Render a visual progress timeline stepper for a ticket's lifecycle."""
    try:
        current_idx = TIMELINE_STAGES.index(current_status)
    except ValueError:
        current_idx = 0

    parts: List[str] = ['<div class="stepper-container">']
    for idx, stage in enumerate(TIMELINE_STAGES):
        if idx < current_idx:
            state_cls = "stepper-done"
            icon = "✓"
        elif idx == current_idx:
            state_cls = "stepper-active"
            icon = str(idx + 1)
        else:
            state_cls = "stepper-upcoming"
            icon = str(idx + 1)

        parts.append(
            f'<div class="stepper-step {state_cls}">'
            f'<div class="stepper-circle">{icon}</div>'
            f'<div class="stepper-label">{html.escape(stage)}</div>'
            f"</div>"
        )
        if idx < len(TIMELINE_STAGES) - 1:
            line_cls = "stepper-line stepper-line-done" if idx < current_idx else "stepper-line"
            parts.append(f'<div class="{line_cls}"></div>')

    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


def render_metric_cards(metrics: Dict[str, int]) -> None:
    """Render the 6 enterprise KPI metric cards."""
    cards = [
        ("Total Tickets", metrics.get("Total", 0), "#0F172A"),
        ("Open", metrics.get("Open", 0), "#2563EB"),
        ("In Progress", metrics.get("In Progress", 0), "#D97706"),
        ("Pending", metrics.get("Pending", 0), "#9333EA"),
        ("Resolved", metrics.get("Resolved", 0), "#10B981"),
        ("Closed", metrics.get("Closed", 0), "#64748B"),
    ]
    items_html = []
    for label, value, color in cards:
        items_html.append(
            f'<div class="kpi-card">'
            f'<div class="kpi-label">{html.escape(label)}</div>'
            f'<div class="kpi-value">{value}</div>'
            f'<div class="kpi-accent-bar" style="background:{color};"></div>'
            f"</div>"
        )
    st.markdown(f'<div class="kpi-grid">{"".join(items_html)}</div>', unsafe_allow_html=True)


def _render_horizontal_distribution(
    title: str,
    counts: Dict[str, int],
    color_map: Optional[Dict[str, str]] = None,
    default_color: str = "#2563EB",
) -> None:
    """Render a clean horizontal bar distribution card."""
    total = sum(counts.values()) or 1
    rows_html = []
    for label, count in counts.items():
        pct = round((count / total) * 100)
        color = (color_map or {}).get(label, default_color)
        rows_html.append(
            f'<div class="chart-row">'
            f'<div class="chart-row-header">'
            f"<span>{html.escape(str(label))}</span>"
            f"<span><strong>{count}</strong> ({pct}%)</span>"
            f"</div>"
            f'<div class="chart-bar-track">'
            f'<div class="chart-bar-fill" style="width:{pct}%;background:{color};"></div>'
            f"</div>"
            f"</div>"
        )

    body_html = (
        "".join(rows_html)
        if rows_html
        else '<div style="color:#64748B;font-size:0.85rem;">No data available.</div>'
    )
    st.markdown(
        f'<div class="saas-card">'
        f'<div class="saas-card-title">{html.escape(title)}</div>'
        f"{body_html}"
        f"</div>",
        unsafe_allow_html=True,
    )


def render_admin_analytics(tickets: List[Dict[str, Any]]) -> None:
    """Render status distribution, category distribution, and creation trends from real DB records."""
    if not tickets:
        return

    df = pd.DataFrame(tickets)
    c1, c2, c3 = st.columns([1, 1, 1.2])

    with c1:
        status_counts = df["status"].value_counts().to_dict()
        _render_horizontal_distribution(
            "Status Distribution",
            status_counts,
            color_map=STATUS_COLOR_MAP,
        )

    with c2:
        cat_counts = df["category"].value_counts().to_dict()
        _render_horizontal_distribution(
            "Category Distribution",
            cat_counts,
            default_color="#0F172A",
        )

    with c3:
        st.markdown(
            '<div class="saas-card"><div class="saas-card-title">Ticket Creation Trend</div>',
            unsafe_allow_html=True,
        )
        if "created_at" in df.columns:
            trend_df = df.copy()
            trend_df["date"] = pd.to_datetime(trend_df["created_at"], errors="coerce").dt.date
            daily = trend_df.dropna(subset=["date"]).groupby("date").size().rename("Tickets")
            if not daily.empty:
                st.bar_chart(daily, height=180, use_container_width=True)
            else:
                st.caption("No timestamp data available.")
        st.markdown("</div>", unsafe_allow_html=True)
