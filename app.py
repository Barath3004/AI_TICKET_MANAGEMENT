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

st.set_page_config(
    page_title="AI Support Ticket Management Assistant",
    page_icon="🎫",
    layout="wide",
)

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
    st.header("Customer Support Chat")
    st.write(
        "Describe your issue below. Our AI assistant will collect the necessary details, "
        "confirm them with you, and create a support ticket."
    )

    if st.session_state["created_ticket_ids"]:
        latest_id = st.session_state["created_ticket_ids"][-1]
        st.success(f"Latest created Ticket ID in this session: `{latest_id}`")

    for msg in st.session_state["chat_messages"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if user_input := st.chat_input("Type your message here..."):
        st.session_state["chat_messages"].append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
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
    st.header("Track My Ticket")
    st.write("Enter your Ticket ID to check its current status and progress.")

    with st.form("track_ticket_form"):
        ticket_id_input = st.text_input(
            "Ticket ID",
            placeholder="e.g., TKT-1A2B3C4D",
        )
        submitted = st.form_submit_button("Track Ticket", type="primary")

    if submitted:
        if not ticket_id_input or not ticket_id_input.strip():
            st.warning("Please enter a valid Ticket ID.")
            return

        try:
            ticket = get_ticket_by_id(ticket_id_input.strip())
            if not ticket:
                st.error(f"No ticket found with ID `{ticket_id_input.strip().upper()}`.")
                return

            st.success(f"Ticket `{ticket['ticket_id']}` found.")
            c1, c2 = st.columns(2)
            with c1:
                st.markdown(f"**Ticket ID:** `{ticket['ticket_id']}`")
                st.markdown(f"**Subject:** {ticket['subject']}")
                st.markdown(f"**Category:** {ticket['category']}")
            with c2:
                st.markdown(f"**Current Status:** `{ticket['status']}`")
                st.markdown(f"**Created At:** {ticket['created_at']}")
                st.markdown(f"**Last Updated:** {ticket['updated_at']}")

            activity = get_ticket_activity(ticket["ticket_id"])
            if activity:
                st.subheader("Status History")
                act_df = pd.DataFrame(activity)[
                    ["old_status", "new_status", "created_at"]
                ]
                act_df["old_status"] = act_df["old_status"].fillna("Created")
                st.dataframe(act_df, use_container_width=True, hide_index=True)

        except TicketValidationError as exc:
            st.warning(str(exc))
        except DatabaseError:
            st.error("Unable to retrieve ticket right now. Please try again later.")


def main() -> None:
    st.sidebar.title("Navigation")
    page = st.sidebar.radio(
        "Go to",
        ["Customer Support Chat", "Track My Ticket", "Admin Dashboard"],
    )

    if page == "Customer Support Chat":
        render_customer_chat()
    elif page == "Track My Ticket":
        render_track_ticket()
    elif page == "Admin Dashboard":
        render_admin_dashboard()


if __name__ == "__main__":
    main()
