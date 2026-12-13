import re
import secrets
from typing import Any, Dict, List, Optional

import psycopg2
from psycopg2.extras import RealDictCursor

from database import get_connection

ALLOWED_CATEGORIES = [
    "Network",
    "Hardware",
    "Software",
    "Account",
    "Billing",
    "General Support",
]

ALLOWED_STATUSES = [
    "Open",
    "In Progress",
    "Pending",
    "Resolved",
    "Closed",
]

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


class TicketValidationError(ValueError):
    """Raised when ticket input fails validation."""


class TicketNotFoundError(LookupError):
    """Raised when a ticket cannot be found."""


class DatabaseError(RuntimeError):
    """Raised when a database operation fails."""


def _generate_ticket_id() -> str:
    """Generate an unpredictable, unique-looking ticket ID."""
    return f"TKT-{secrets.token_hex(4).upper()}"


def _validate_non_empty(value: Optional[str], field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise TicketValidationError(f"{field_name} is required and cannot be empty.")
    return value.strip()


def validate_email(email: Optional[str]) -> str:
    cleaned = _validate_non_empty(email, "Customer email")
    if not EMAIL_REGEX.match(cleaned):
        raise TicketValidationError("Invalid email format.")
    return cleaned


def validate_category(category: Optional[str]) -> str:
    cleaned = _validate_non_empty(category, "Category")
    if cleaned not in ALLOWED_CATEGORIES:
        raise TicketValidationError(
            f"Invalid category '{cleaned}'. Allowed categories: {', '.join(ALLOWED_CATEGORIES)}."
        )
    return cleaned


def validate_status(status: Optional[str]) -> str:
    cleaned = _validate_non_empty(status, "Status")
    if cleaned not in ALLOWED_STATUSES:
        raise TicketValidationError(
            f"Invalid status '{cleaned}'. Allowed statuses: {', '.join(ALLOWED_STATUSES)}."
        )
    return cleaned


def create_ticket(
    customer_name: str,
    customer_email: str,
    subject: str,
    description: str,
    category: str,
) -> Dict[str, Any]:
    """Validate inputs, insert a new ticket, and record initial activity."""
    name = _validate_non_empty(customer_name, "Customer name")
    email = validate_email(customer_email)
    subj = _validate_non_empty(subject, "Subject")
    desc = _validate_non_empty(description, "Description")
    cat = validate_category(category)

    conn = None
    try:
        conn = get_connection()
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                ticket_id = _generate_ticket_id()
                # Retry once if an unlikely collision occurs
                for _ in range(3):
                    cur.execute(
                        "SELECT 1 FROM tickets WHERE ticket_id = %s;",
                        (ticket_id,),
                    )
                    if cur.fetchone() is None:
                        break
                    ticket_id = _generate_ticket_id()

                cur.execute(
                    """
                    INSERT INTO tickets (
                        ticket_id,
                        customer_name,
                        customer_email,
                        subject,
                        description,
                        category,
                        status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, 'Open')
                    RETURNING
                        id,
                        ticket_id,
                        customer_name,
                        customer_email,
                        subject,
                        description,
                        category,
                        status,
                        created_at,
                        updated_at;
                    """,
                    (ticket_id, name, email, subj, desc, cat),
                )
                ticket = dict(cur.fetchone())

                cur.execute(
                    """
                    INSERT INTO ticket_activity (ticket_id, old_status, new_status)
                    VALUES (%s, %s, %s);
                    """,
                    (ticket["id"], None, "Open"),
                )
                return ticket
    except TicketValidationError:
        raise
    except (psycopg2.Error, ValueError) as exc:
        raise DatabaseError("Failed to create support ticket due to a database error.") from exc
    finally:
        if conn is not None:
            conn.close()


def get_ticket_by_id(ticket_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve a single ticket by its public ticket_id."""
    cleaned_id = _validate_non_empty(ticket_id, "Ticket ID").upper()

    conn = None
    try:
        conn = get_connection()
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT
                    id,
                    ticket_id,
                    customer_name,
                    customer_email,
                    subject,
                    description,
                    category,
                    status,
                    created_at,
                    updated_at
                FROM tickets
                WHERE ticket_id = %s;
                """,
                (cleaned_id,),
            )
            row = cur.fetchone()
            return dict(row) if row else None
    except (psycopg2.Error, ValueError) as exc:
        raise DatabaseError("Failed to retrieve ticket due to a database error.") from exc
    finally:
        if conn is not None:
            conn.close()


def update_ticket_status(ticket_id: str, new_status: str) -> Dict[str, Any]:
    """Update a ticket's status, update updated_at, and record activity if changed."""
    cleaned_id = _validate_non_empty(ticket_id, "Ticket ID").upper()
    validated_status = validate_status(new_status)

    conn = None
    try:
        conn = get_connection()
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT
                        id,
                        ticket_id,
                        customer_name,
                        customer_email,
                        subject,
                        description,
                        category,
                        status,
                        created_at,
                        updated_at
                    FROM tickets
                    WHERE ticket_id = %s
                    FOR UPDATE;
                    """,
                    (cleaned_id,),
                )
                existing = cur.fetchone()
                if existing is None:
                    raise TicketNotFoundError(f"Ticket '{cleaned_id}' was not found.")

                old_status = existing["status"]
                if old_status == validated_status:
                    return dict(existing)

                cur.execute(
                    """
                    UPDATE tickets
                    SET status = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s
                    RETURNING
                        id,
                        ticket_id,
                        customer_name,
                        customer_email,
                        subject,
                        description,
                        category,
                        status,
                        created_at,
                        updated_at;
                    """,
                    (validated_status, existing["id"]),
                )
                updated = dict(cur.fetchone())

                cur.execute(
                    """
                    INSERT INTO ticket_activity (ticket_id, old_status, new_status)
                    VALUES (%s, %s, %s);
                    """,
                    (existing["id"], old_status, validated_status),
                )
                return updated
    except (TicketValidationError, TicketNotFoundError):
        raise
    except (psycopg2.Error, ValueError) as exc:
        raise DatabaseError("Failed to update ticket status due to a database error.") from exc
    finally:
        if conn is not None:
            conn.close()


def get_all_tickets(limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
    """Retrieve tickets ordered by newest first with pagination."""
    conn = None
    try:
        conn = get_connection()
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT
                    id,
                    ticket_id,
                    customer_name,
                    customer_email,
                    subject,
                    description,
                    category,
                    status,
                    created_at,
                    updated_at
                FROM tickets
                ORDER BY created_at DESC
                LIMIT %s OFFSET %s;
                """,
                (limit, offset),
            )
            return [dict(row) for row in cur.fetchall()]
    except (psycopg2.Error, ValueError) as exc:
        raise DatabaseError("Failed to fetch tickets due to a database error.") from exc
    finally:
        if conn is not None:
            conn.close()


def search_tickets(
    query: Optional[str] = None,
    status: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> List[Dict[str, Any]]:
    """Search tickets by ticket_id, customer_name, or customer_email, with optional filters."""
    conditions = []
    params: List[Any] = []

    if query and query.strip():
        like_pattern = f"%{query.strip()}%"
        conditions.append(
            "(ticket_id ILIKE %s OR customer_name ILIKE %s OR customer_email ILIKE %s)"
        )
        params.extend([like_pattern, like_pattern, like_pattern])

    if status and status != "All":
        validated_status = validate_status(status)
        conditions.append("status = %s")
        params.append(validated_status)

    if category and category != "All":
        validated_category = validate_category(category)
        conditions.append("category = %s")
        params.append(validated_category)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    params.extend([limit, offset])

    conn = None
    try:
        conn = get_connection()
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                f"""
                SELECT
                    id,
                    ticket_id,
                    customer_name,
                    customer_email,
                    subject,
                    description,
                    category,
                    status,
                    created_at,
                    updated_at
                FROM tickets
                {where_clause}
                ORDER BY created_at DESC
                LIMIT %s OFFSET %s;
                """,
                tuple(params),
            )
            return [dict(row) for row in cur.fetchall()]
    except TicketValidationError:
        raise
    except (psycopg2.Error, ValueError) as exc:
        raise DatabaseError("Failed to search tickets due to a database error.") from exc
    finally:
        if conn is not None:
            conn.close()


def get_ticket_metrics() -> Dict[str, int]:
    """Return live counts of total tickets and each status."""
    metrics = {
        "Total": 0,
        "Open": 0,
        "In Progress": 0,
        "Pending": 0,
        "Resolved": 0,
        "Closed": 0,
    }

    conn = None
    try:
        conn = get_connection()
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT status, COUNT(*) AS count
                FROM tickets
                GROUP BY status;
                """
            )
            for row in cur.fetchall():
                status_name = row["status"]
                count = int(row["count"])
                if status_name in metrics:
                    metrics[status_name] = count
                metrics["Total"] += count
            return metrics
    except (psycopg2.Error, ValueError) as exc:
        raise DatabaseError("Failed to retrieve ticket metrics due to a database error.") from exc
    finally:
        if conn is not None:
            conn.close()


def get_ticket_activity(ticket_id: str) -> List[Dict[str, Any]]:
    """Retrieve chronological status activity history for a given ticket_id."""
    cleaned_id = _validate_non_empty(ticket_id, "Ticket ID").upper()

    conn = None
    try:
        conn = get_connection()
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT
                    ta.id,
                    t.ticket_id,
                    ta.old_status,
                    ta.new_status,
                    ta.created_at
                FROM ticket_activity ta
                JOIN tickets t ON t.id = ta.ticket_id
                WHERE t.ticket_id = %s
                ORDER BY ta.created_at ASC, ta.id ASC;
                """,
                (cleaned_id,),
            )
            return [dict(row) for row in cur.fetchall()]
    except (psycopg2.Error, ValueError) as exc:
        raise DatabaseError("Failed to retrieve ticket activity due to a database error.") from exc
    finally:
        if conn is not None:
            conn.close()
