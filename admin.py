import hmac
import html
import os
from typing import Optional

import pandas as pd
import streamlit as st

from ticket_service import (
    ALLOWED_CATEGORIES,
    ALLOWED_STATUSES,
    DatabaseError,
    TicketNotFoundError,
    TicketValidationError,
    get_ticket_activity,
    get_ticket_by_id,
    get_ticket_metrics,
    search_tickets,
    update_ticket_status,
)
from ui_components import (
    category_badge_html,
    render_admin_analytics,
    render_metric_cards,
    render_page_header,
    status_badge_html,
)


def _get_configured_admin_pin() -> Optional[str]:
    pin = os.getenv("ADMIN_PIN")
    if not pin:
        try:
            pin = st.secrets.get("ADMIN_PIN")
        except Exception:
            pin = None
    return pin.strip() if isinstance(pin, str) and pin.strip() else None


def is_admin_authenticated() -> bool:
    return bool(st.session_state.get("is_admin_authenticated", False))


def require_admin() -> None:
    """Fail-closed authorization check for every admin operation."""
    if not _get_configured_admin_pin():
        st.session_state["is_admin_authenticated"] = False
        raise PermissionError("Admin access is disabled: ADMIN_PIN is not configured.")
    if not is_admin_authenticated():
        raise PermissionError("Unauthorized: Admin authentication required.")


def admin_update_status(ticket_id: str, new_status: str):
    """Authorized wrapper for updating ticket status."""
    require_admin()
    return update_ticket_status(ticket_id, new_status)


def logout_admin() -> None:
    st.session_state["is_admin_authenticated"] = False
    st.session_state.pop("admin_confirm_status_change", None)


def render_admin_dashboard() -> None:
    configured_pin = _get_configured_admin_pin()
    if not configured_pin:
        st.session_state["is_admin_authenticated"] = False
        render_page_header(
            title="Admin Dashboard",
            subtitle="Enterprise support operations and ticket lifecycle management.",
            badge="Configuration Required",
        )
        st.error("Admin access is disabled because `ADMIN_PIN` is not configured.")
        return

    if not is_admin_authenticated():
        render_page_header(
            title="Admin Portal",
            subtitle="Sign in with your administrator PIN to manage support tickets.",
            badge="Protected Area",
        )
        col_l, col_center, col_r = st.columns([1, 1.4, 1])
        with col_center:
            st.markdown(
                """
                <div class="saas-card">
                    <div class="saas-card-title">Administrator Authentication</div>
                    <p style="font-size:0.85rem;color:#64748B;margin-bottom:0.75rem;">
                        Enter your configured Admin PIN to access live ticket metrics and status controls.
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            with st.form("admin_login_form"):
                entered_pin = st.text_input(
                    "Admin PIN",
                    type="password",
                    placeholder="Enter PIN",
                )
                submitted = st.form_submit_button(
                    "Sign In to Dashboard", type="primary", use_container_width=True
                )
                if submitted:
                    if hmac.compare_digest(entered_pin.strip(), configured_pin):
                        st.session_state["is_admin_authenticated"] = True
                        st.success("Authentication successful.")
                        st.rerun()
                    else:
                        st.error("Invalid Admin PIN.")
        return

    # Authenticated Enterprise Header + Logout
    col_header, col_logout = st.columns([5.5, 1])
    with col_header:
        render_page_header(
            title="Admin Dashboard",
            subtitle="Real-time ticket operations, analytics, and status management.",
            badge="Authenticated Session: Admin",
        )
    with col_logout:
        st.markdown("<div style='height:1.1rem;'></div>", unsafe_allow_html=True)
        if st.button("Logout", use_container_width=True):
            logout_admin()
            st.rerun()

    # Live Dashboard Metrics
    try:
        require_admin()
        metrics = get_ticket_metrics()
    except (PermissionError, DatabaseError) as exc:
        st.error(str(exc))
        return

    render_metric_cards(metrics)

    # Search & Filter Controls
    st.markdown("#### Ticket Queue & Analytics")
    f1, f2, f3 = st.columns([2.2, 1, 1])
    with f1:
        search_query = st.text_input(
            "Search Tickets",
            placeholder="Search by Ticket ID, Customer Name, or Email...",
        )
    with f2:
        status_filter = st.selectbox("Status", ["All"] + ALLOWED_STATUSES)
    with f3:
        category_filter = st.selectbox("Category", ["All"] + ALLOWED_CATEGORIES)

    try:
        require_admin()
        tickets = search_tickets(
            query=search_query,
            status=status_filter,
            category=category_filter,
            limit=200,
            offset=0,
        )
    except (PermissionError, TicketValidationError, DatabaseError) as exc:
        st.error(str(exc))
        return

    if not tickets:
        st.info("No tickets match the current search/filter criteria.")
        return

    # Analytics Charts (from real PostgreSQL records)
    render_admin_analytics(tickets)

    # Searchable Ticket Table
    df = pd.DataFrame(tickets)
    display_cols = [
        "ticket_id",
        "customer_name",
        "customer_email",
        "subject",
        "category",
        "status",
        "created_at",
        "updated_at",
    ]
    st.dataframe(df[display_cols], use_container_width=True, hide_index=True)

    st.divider()

    # Ticket Details & Status Update
    st.markdown("#### Ticket Inspector & Status Update")
    ticket_options = [t["ticket_id"] for t in tickets]
    selected_ticket_id = st.selectbox("Select Ticket ID", ticket_options)

    if selected_ticket_id:
        try:
            require_admin()
            ticket = get_ticket_by_id(selected_ticket_id)
            activity = get_ticket_activity(selected_ticket_id)
        except (PermissionError, DatabaseError) as exc:
            st.error(str(exc))
            return

        if not ticket:
            st.warning("Selected ticket could not be found.")
            return

        status_html = status_badge_html(ticket["status"])
        cat_html = category_badge_html(ticket["category"])
        st.markdown(
            f"""
            <div class="saas-card">
                <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:1rem;flex-wrap:wrap;">
                    <div>
                        <div style="font-size:0.78rem;font-weight:600;color:#64748B;text-transform:uppercase;letter-spacing:0.04em;">
                            {html.escape(ticket['ticket_id'])}
                        </div>
                        <div style="font-size:1.15rem;font-weight:700;color:#0F172A;margin-top:0.2rem;">
                            {html.escape(ticket['subject'])}
                        </div>
                    </div>
                    <div style="display:flex;gap:0.5rem;align-items:center;">
                        {cat_html}
                        {status_html}
                    </div>
                </div>
                <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0.65rem;margin-top:0.9rem;padding-top:0.85rem;border-top:1px solid #E2E8F0;font-size:0.84rem;color:#475569;">
                    <div><strong>Customer:</strong> {html.escape(ticket['customer_name'])}</div>
                    <div><strong>Email:</strong> {html.escape(ticket['customer_email'])}</div>
                    <div><strong>Created:</strong> {html.escape(str(ticket['created_at']))}</div>
                    <div><strong>Last Updated:</strong> {html.escape(str(ticket['updated_at']))}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        col_desc, col_update = st.columns([1.4, 1])

        with col_desc:
            st.markdown("**Original Customer Complaint (Read-Only)**")
            st.text_area(
                "Original Complaint Description",
                value=ticket["description"],
                height=140,
                disabled=True,
                label_visibility="collapsed",
            )

        with col_update:
            st.markdown("**Update Ticket Status**")
            current_index = ALLOWED_STATUSES.index(ticket["status"])
            new_status = st.selectbox(
                "New Status",
                ALLOWED_STATUSES,
                index=current_index,
                key=f"status_select_{ticket['ticket_id']}",
            )

            if new_status != ticket["status"]:
                confirm = st.checkbox(
                    f"Confirm changing `{ticket['ticket_id']}` from `{ticket['status']}` to `{new_status}`",
                    key=f"confirm_{ticket['ticket_id']}",
                )
                if st.button(
                    "Update Status",
                    type="primary",
                    disabled=not confirm,
                    use_container_width=True,
                ):
                    try:
                        admin_update_status(ticket["ticket_id"], new_status)
                        st.success(
                            f"Ticket `{ticket['ticket_id']}` status updated to `{new_status}`."
                        )
                        st.rerun()
                    except (
                        PermissionError,
                        TicketValidationError,
                        TicketNotFoundError,
                        DatabaseError,
                    ) as exc:
                        st.error(str(exc))
            else:
                st.caption("Select a different status above to update this ticket.")

        # Activity History
        st.markdown("#### Status Activity History")
        if activity:
            act_df = pd.DataFrame(activity)[["old_status", "new_status", "created_at"]]
            act_df["old_status"] = act_df["old_status"].fillna("Created")
            act_df.columns = ["Previous Status", "New Status", "Timestamp"]
            st.dataframe(act_df, use_container_width=True, hide_index=True)
        else:
            st.info("No activity history recorded for this ticket.")
