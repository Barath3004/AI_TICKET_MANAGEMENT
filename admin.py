import hmac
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
    st.header("Admin Dashboard")

    configured_pin = _get_configured_admin_pin()
    if not configured_pin:
        st.session_state["is_admin_authenticated"] = False
        st.error("Admin access is disabled because `ADMIN_PIN` is not configured.")
        return

    if not is_admin_authenticated():
        st.subheader("Administrator Login")
        with st.form("admin_login_form"):
            entered_pin = st.text_input("Enter Admin PIN", type="password")
            submitted = st.form_submit_button("Login")
            if submitted:
                if hmac.compare_digest(entered_pin.strip(), configured_pin):
                    st.session_state["is_admin_authenticated"] = True
                    st.success("Authentication successful.")
                    st.rerun()
                else:
                    st.error("Invalid Admin PIN.")
        return

    # Top bar with Logout
    col_title, col_logout = st.columns([6, 1])
    with col_title:
        st.caption("Authenticated as Administrator")
    with col_logout:
        if st.button("Logout", use_container_width=True):
            logout_admin()
            st.rerun()

    # Live Dashboard Metrics
    try:
        require_admin()
        metrics = get_ticket_metrics()
    except PermissionError as exc:
        st.error(str(exc))
        return
    except DatabaseError as exc:
        st.error(str(exc))
        return

    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("Total", metrics["Total"])
    m2.metric("Open", metrics["Open"])
    m3.metric("In Progress", metrics["In Progress"])
    m4.metric("Pending", metrics["Pending"])
    m5.metric("Resolved", metrics["Resolved"])
    m6.metric("Closed", metrics["Closed"])

    st.divider()

    # Search & Filter Controls
    st.subheader("Ticket Management")
    f1, f2, f3 = st.columns([2, 1, 1])
    with f1:
        search_query = st.text_input(
            "Search by Ticket ID, Customer Name, or Email",
            placeholder="e.g., TKT-1A2B3C4D, Jane Doe, jane@example.com",
        )
    with f2:
        status_filter = st.selectbox("Filter by Status", ["All"] + ALLOWED_STATUSES)
    with f3:
        category_filter = st.selectbox("Filter by Category", ["All"] + ALLOWED_CATEGORIES)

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
    st.subheader("Ticket Details & Status Update")
    ticket_options = [t["ticket_id"] for t in tickets]
    selected_ticket_id = st.selectbox("Select a Ticket ID to inspect", ticket_options)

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

        d1, d2 = st.columns(2)
        with d1:
            st.markdown(f"**Ticket ID:** `{ticket['ticket_id']}`")
            st.markdown(f"**Customer Name:** {ticket['customer_name']}")
            st.markdown(f"**Customer Email:** {ticket['customer_email']}")
            st.markdown(f"**Category:** {ticket['category']}")
        with d2:
            st.markdown(f"**Current Status:** `{ticket['status']}`")
            st.markdown(f"**Subject:** {ticket['subject']}")
            st.markdown(f"**Created At:** {ticket['created_at']}")
            st.markdown(f"**Last Updated:** {ticket['updated_at']}")

        st.markdown("**Original Complaint Description (Read-Only):**")
        st.text_area(
            "Original Complaint Description",
            value=ticket["description"],
            height=120,
            disabled=True,
            label_visibility="collapsed",
        )

        # Status Update with Confirmation
        st.markdown("### Update Ticket Status")
        current_index = ALLOWED_STATUSES.index(ticket["status"])
        new_status = st.selectbox(
            "New Status",
            ALLOWED_STATUSES,
            index=current_index,
            key=f"status_select_{ticket['ticket_id']}",
        )

        if new_status != ticket["status"]:
            confirm = st.checkbox(
                f"Confirm changing status of `{ticket['ticket_id']}` from `{ticket['status']}` to `{new_status}`",
                key=f"confirm_{ticket['ticket_id']}",
            )
            if st.button("Update Status", type="primary", disabled=not confirm):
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
        st.markdown("### Status Activity History")
        if activity:
            act_df = pd.DataFrame(activity)[["old_status", "new_status", "created_at"]]
            act_df["old_status"] = act_df["old_status"].fillna("Created")
            st.dataframe(act_df, use_container_width=True, hide_index=True)
        else:
            st.info("No activity history recorded for this ticket.")
