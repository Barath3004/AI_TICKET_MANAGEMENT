import html
import pandas as pd
import streamlit as st

from admin import render_admin_dashboard
from ai_assistant import run_chat_turn
from ticket_service import (
    DatabaseError,
    TicketValidationError,
    get_ticket_activity,
    get_ticket_by_id,
)
from ui_components import (
    category_badge_html,
    inject_custom_css,
    render_page_header,
    render_sidebar_brand,
    render_ticket_confirmation_banner,
    render_ticket_progress_stepper,
    render_welcome_card,
    status_badge_html,
)

st.set_page_config(
    page_title="SupportDesk AI — Ticket Management",
    page_icon="🎫",
    layout="wide",
)

inject_custom_css()

# Initialize session state safely
if "chat_messages" not in st.session_state:
    st.session_state["chat_messages"] = [
        {
            "role": "assistant",
            "content": (
                "Hello! I'm your AI Support Ticket Assistant. "
                "I can help you submit a new support ticket or check the status of an existing one. "
                "How can I help you today?"
            ),
        }
    ]

if "created_ticket_ids" not in st.session_state:
    st.session_state["created_ticket_ids"] = []


def render_customer_chat() -> None:
    render_page_header(
        title="Customer Support Chat",
        subtitle="Describe your issue and our AI assistant will log a support ticket for you.",
        badge="AI Assistant Online",
    )

    render_welcome_card()

    if st.session_state["created_ticket_ids"]:
        latest_id = st.session_state["created_ticket_ids"][-1]
        render_ticket_confirmation_banner(latest_id)

    for msg in st.session_state["chat_messages"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if user_input := st.chat_input("Describe your issue or ask about a ticket..."):
        st.session_state["chat_messages"].append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        with st.chat_message("assistant"):
            with st.spinner("Analyzing your request..."):
                history_before_current = st.session_state["chat_messages"][:-1]
                reply, updated_ids = run_chat_turn(
                    chat_history=history_before_current,
                    user_message=user_input,
                    created_ticket_ids=st.session_state["created_ticket_ids"],
                )
                st.session_state["created_ticket_ids"] = updated_ids
                st.markdown(reply)

        st.session_state["chat_messages"].append(
            {"role": "assistant", "content": reply}
        )
        if len(updated_ids) > 0:
            st.rerun()


def render_track_ticket() -> None:
    render_page_header(
        title="Track My Ticket",
        subtitle="Enter your unique Ticket ID to view real-time status, progress, and activity history.",
        badge="Live Status",
    )

    with st.form("track_ticket_form"):
        col_input, col_btn = st.columns([4, 1])
        with col_input:
            ticket_id_input = st.text_input(
                "Ticket ID",
                placeholder="e.g., TKT-1A2B3C4D",
                label_visibility="collapsed",
            )
        with col_btn:
            submitted = st.form_submit_button(
                "Track Ticket", type="primary", use_container_width=True
            )

    if submitted:
        if not ticket_id_input or not ticket_id_input.strip():
            st.warning("Please enter a valid Ticket ID.")
            return

        try:
            ticket = get_ticket_by_id(ticket_id_input.strip())
            if not ticket:
                st.error(f"No ticket found with ID `{ticket_id_input.strip().upper()}`.")
                return

            status_html = status_badge_html(ticket["status"])
            cat_html = category_badge_html(ticket["category"])
            st.markdown(
                f"""
                <div class="saas-card">
                    <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:1rem;flex-wrap:wrap;">
                        <div>
                            <div style="font-size:0.78rem;font-weight:600;color:#64748B;text-transform:uppercase;letter-spacing:0.04em;">
                                Ticket {html.escape(ticket['ticket_id'])}
                            </div>
                            <div style="font-size:1.2rem;font-weight:700;color:#0F172A;margin-top:0.2rem;">
                                {html.escape(ticket['subject'])}
                            </div>
                        </div>
                        <div style="display:flex;gap:0.5rem;align-items:center;">
                            {cat_html}
                            {status_html}
                        </div>
                    </div>
                    <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0.75rem;margin-top:1rem;padding-top:0.85rem;border-top:1px solid #E2E8F0;font-size:0.84rem;color:#475569;">
                        <div><strong>Created:</strong> {html.escape(str(ticket['created_at']))}</div>
                        <div><strong>Last Updated:</strong> {html.escape(str(ticket['updated_at']))}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            render_ticket_progress_stepper(ticket["status"])

            activity = get_ticket_activity(ticket["ticket_id"])
            if activity:
                st.markdown("#### Status Activity History")
                act_df = pd.DataFrame(activity)[
                    ["old_status", "new_status", "created_at"]
                ]
                act_df["old_status"] = act_df["old_status"].fillna("Created")
                act_df.columns = ["Previous Status", "New Status", "Timestamp"]
                st.dataframe(act_df, use_container_width=True, hide_index=True)

        except TicketValidationError as exc:
            st.warning(str(exc))
        except DatabaseError:
            st.error("Unable to retrieve ticket right now. Please try again later.")


def main() -> None:
    render_sidebar_brand()
    page = st.sidebar.radio(
        "Workspace",
        ["Customer Support Chat", "Track My Ticket", "Admin Dashboard"],
    )
    st.sidebar.markdown(
        """
        <div class="sidebar-footer-note">
            <strong>SupportDesk AI</strong><br/>
            Powered by Gemini AI &amp; PostgreSQL. All ticket records and updates are live.
        </div>
        """,
        unsafe_allow_html=True,
    )

    if page == "Customer Support Chat":
        render_customer_chat()
    elif page == "Track My Ticket":
        render_track_ticket()
    elif page == "Admin Dashboard":
        render_admin_dashboard()


if __name__ == "__main__":
    main()
