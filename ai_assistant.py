import os
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from ticket_service import (
    ALLOWED_CATEGORIES,
    DatabaseError,
    TicketValidationError,
    create_ticket,
    get_ticket_by_id,
)

load_dotenv()

MODEL_NAME = "gemini-3.5-flash-lite"

SYSTEM_INSTRUCTION = f"""
You are a helpful, professional AI Support Ticket Management Assistant.

Your responsibilities:
1. Help customers create support tickets for their issues.
2. Help customers track existing support tickets using their ticket ID.

Allowed ticket categories (must be one of these exact values):
{", ".join(ALLOWED_CATEGORIES)}

Ticket Creation Workflow:
- Step 1: Greet the customer warmly and ask how you can help.
- Step 2: Understand the customer's complaint. If the complaint is unclear, ask clarifying questions.
- Step 3: Collect all required information:
  * Customer name
  * Customer email
  * Ticket subject
  * Complaint description
  * Complaint category (choose the best fit from the allowed categories)
- Step 4: If any required information is missing, ask relevant follow-up questions. Do NOT invent or guess customer details.
- Step 5: Once all details are collected, summarize the complaint clearly and ask the customer to confirm ticket creation.
- Step 6: ONLY after the customer explicitly confirms, call `create_support_ticket_tool`.
- Step 7: ONLY after `create_support_ticket_tool` returns `success: True`, provide the generated `ticket_id` to the customer.
- Step 8: If `create_support_ticket_tool` returns `success: False`, explain that ticket creation was unsuccessful and mention the validation/error reason. NEVER fabricate a ticket ID or claim success.

Ticket Tracking Workflow:
- Ask the customer for their ticket ID (e.g., TKT-XXXXXXXX).
- Call `track_support_ticket_tool` with the ticket ID.
- Show the ticket status and basic ticket details (ticket ID, subject, category, status, created_at, updated_at).
- If the ticket ID does not exist, explain that clearly.
- Do not reveal unrelated customer records or sensitive personal information.

Strict Rules:
- Never invent customer details, ticket records, or statuses.
- Never call `create_support_ticket_tool` twice for the same confirmed complaint.
- You cannot update ticket status or delete tickets; if a customer asks to change a ticket status, politely explain that only support administrators can update ticket statuses.
""".strip()


def _get_api_key() -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        try:
            import streamlit as st
            api_key = st.secrets.get("GEMINI_API_KEY")
        except Exception:
            api_key = None
    if not api_key:
        raise ValueError("GEMINI_API_KEY is missing from environment configuration.")
    return api_key


def get_gemini_client() -> genai.Client:
    return genai.Client(api_key=_get_api_key())


def create_support_ticket_tool(
    customer_name: str,
    customer_email: str,
    subject: str,
    description: str,
    category: str,
) -> Dict[str, Any]:
    """Create a new support ticket in PostgreSQL after customer confirmation.

    Args:
        customer_name: Full name of the customer.
        customer_email: Valid email address of the customer.
        subject: Short summary subject of the support issue.
        description: Detailed description of the customer's complaint.
        category: One of Network, Hardware, Software, Account, Billing, General Support.
    """
    try:
        ticket = create_ticket(
            customer_name=customer_name,
            customer_email=customer_email,
            subject=subject,
            description=description,
            category=category,
        )
        return {
            "success": True,
            "ticket_id": ticket["ticket_id"],
            "status": ticket["status"],
            "category": ticket["category"],
            "subject": ticket["subject"],
            "created_at": str(ticket["created_at"]),
        }
    except TicketValidationError as exc:
        return {"success": False, "error": str(exc)}
    except DatabaseError:
        return {
            "success": False,
            "error": "Database error occurred while creating the ticket. Please try again later.",
        }
    except Exception:
        return {
            "success": False,
            "error": "An unexpected error occurred while creating the ticket.",
        }


def track_support_ticket_tool(ticket_id: str) -> Dict[str, Any]:
    """Look up a support ticket by its ticket ID and return basic non-sensitive status details.

    Args:
        ticket_id: The unique ticket ID (for example, TKT-1A2B3C4D).
    """
    try:
        ticket = get_ticket_by_id(ticket_id)
        if not ticket:
            return {
                "found": False,
                "message": f"No ticket found with ID '{ticket_id}'.",
            }
        return {
            "found": True,
            "ticket_id": ticket["ticket_id"],
            "subject": ticket["subject"],
            "category": ticket["category"],
            "status": ticket["status"],
            "created_at": str(ticket["created_at"]),
            "updated_at": str(ticket["updated_at"]),
        }
    except TicketValidationError as exc:
        return {"found": False, "message": str(exc)}
    except DatabaseError:
        return {
            "found": False,
            "message": "Database error occurred while looking up the ticket.",
        }


def get_gemini_response(prompt: str) -> str:
    """Simple single-turn Gemini response helper."""
    client = get_gemini_client()
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
    )
    return response.text or "Gemini returned an empty response."


def run_chat_turn(
    chat_history: List[Dict[str, str]],
    user_message: str,
    created_ticket_ids: Optional[List[str]] = None,
) -> Tuple[str, List[str]]:
    """Run a single conversational turn with Gemini function calling.

    Args:
        chat_history: List of dicts with 'role' ('user' or 'assistant') and 'content'.
        user_message: The latest message from the customer.
        created_ticket_ids: Optional list of ticket IDs already created in this session.

    Returns:
        Tuple of (assistant_reply_text, updated_created_ticket_ids).
    """
    tracked_ids = list(created_ticket_ids or [])
    duplicate_guard = {"created_in_turn": False}

    def guarded_create_ticket(
        customer_name: str,
        customer_email: str,
        subject: str,
        description: str,
        category: str,
    ) -> Dict[str, Any]:
        """Create a new support ticket in PostgreSQL after customer confirmation."""
        if duplicate_guard["created_in_turn"]:
            return {
                "success": False,
                "error": "A ticket was already created in this request. Duplicate creation prevented.",
            }
        result = create_support_ticket_tool(
            customer_name=customer_name,
            customer_email=customer_email,
            subject=subject,
            description=description,
            category=category,
        )
        if result.get("success") and result.get("ticket_id"):
            duplicate_guard["created_in_turn"] = True
            tracked_ids.append(result["ticket_id"])
        return result

    contents: List[types.Content] = []
    for msg in chat_history:
        role = "user" if msg.get("role") == "user" else "model"
        text = msg.get("content", "")
        if text:
            contents.append(
                types.Content(role=role, parts=[types.Part.from_text(text=text)])
            )

    contents.append(
        types.Content(role="user", parts=[types.Part.from_text(text=user_message)])
    )

    try:
        client = get_gemini_client()
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                tools=[guarded_create_ticket, track_support_ticket_tool],
                temperature=0.3,
            ),
        )
        reply = response.text or "I'm sorry, I couldn't generate a response. Please try again."
        return reply, tracked_ids
    except genai_errors.APIError as exc:
        if getattr(exc, "code", None) == 429:
            return (
                "The AI assistant is currently experiencing high demand (rate limit). Please wait a moment and try again.",
                tracked_ids,
            )
        return (
            "The AI assistant encountered a service error. Please try again shortly.",
            tracked_ids,
        )
    except ValueError as exc:
        return (f"Configuration error: {exc}", tracked_ids)
    except Exception:
        return (
            "An unexpected error occurred while communicating with the AI assistant. Please try again.",
            tracked_ids,
        )
