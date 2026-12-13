import os
import unittest
from unittest.mock import MagicMock, patch

from google.genai import errors as genai_errors

import admin
import ai_assistant
import ticket_service
from database import get_connection


class TestTicketManagementSystem(unittest.TestCase):
    created_ticket_ids = []

    @classmethod
    def tearDownClass(cls):
        """Safely clean up only test records created during this test run."""
        if not cls.created_ticket_ids:
            return
        conn = None
        try:
            conn = get_connection()
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        DELETE FROM ticket_activity
                        WHERE ticket_id IN (
                            SELECT id FROM tickets WHERE ticket_id = ANY(%s)
                        );
                        """,
                        (cls.created_ticket_ids,),
                    )
                    cur.execute(
                        "DELETE FROM tickets WHERE ticket_id = ANY(%s);",
                        (cls.created_ticket_ids,),
                    )
        finally:
            if conn is not None:
                conn.close()

    def test_01_postgresql_connection(self):
        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                self.assertEqual(cur.fetchone()[0], 1)
        finally:
            conn.close()

    def test_02_create_ticket_and_unique_ids(self):
        t1 = ticket_service.create_ticket(
            customer_name="Test User One",
            customer_email="test1@example.com",
            subject="Test WiFi Issue",
            description="Cannot connect to office WiFi.",
            category="Network",
        )
        t2 = ticket_service.create_ticket(
            customer_name="Test User Two",
            customer_email="test2@example.com",
            subject="Test Laptop Issue",
            description="Laptop screen flickers.",
            category="Hardware",
        )
        self.created_ticket_ids.extend([t1["ticket_id"], t2["ticket_id"]])

        self.assertTrue(t1["ticket_id"].startswith("TKT-"))
        self.assertTrue(t2["ticket_id"].startswith("TKT-"))
        self.assertNotEqual(t1["ticket_id"], t2["ticket_id"])
        self.assertEqual(t1["status"], "Open")

    def test_03_required_field_validation(self):
        with self.assertRaises(ticket_service.TicketValidationError):
            ticket_service.create_ticket("", "a@b.com", "Subj", "Desc", "Network")
        with self.assertRaises(ticket_service.TicketValidationError):
            ticket_service.create_ticket("Name", "a@b.com", "   ", "Desc", "Network")
        with self.assertRaises(ticket_service.TicketValidationError):
            ticket_service.create_ticket("Name", "a@b.com", "Subj", "Desc", "InvalidCat")

    def test_04_invalid_email_handling(self):
        with self.assertRaises(ticket_service.TicketValidationError):
            ticket_service.create_ticket(
                "Name", "not-an-email", "Subj", "Desc", "Software"
            )

    def test_05_ticket_retrieval_and_invalid_id(self):
        created = ticket_service.create_ticket(
            customer_name="Lookup User",
            customer_email="lookup@example.com",
            subject="Account Locked",
            description="My account is locked after password reset.",
            category="Account",
        )
        self.created_ticket_ids.append(created["ticket_id"])

        fetched = ticket_service.get_ticket_by_id(created["ticket_id"])
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched["subject"], "Account Locked")

        missing = ticket_service.get_ticket_by_id("TKT-DOESNOTEXIST99")
        self.assertIsNone(missing)

    def test_06_status_update_activity_and_description_preservation(self):
        original_desc = "Original billing complaint: charged twice on invoice #999."
        created = ticket_service.create_ticket(
            customer_name="Billing User",
            customer_email="billing@example.com",
            subject="Double Charge",
            description=original_desc,
            category="Billing",
        )
        tid = created["ticket_id"]
        self.created_ticket_ids.append(tid)

        # Initial activity should have 1 record (None -> Open)
        act1 = ticket_service.get_ticket_activity(tid)
        self.assertEqual(len(act1), 1)
        self.assertIsNone(act1[0]["old_status"])
        self.assertEqual(act1[0]["new_status"], "Open")

        # Updating to same status should NOT add activity
        ticket_service.update_ticket_status(tid, "Open")
        act_same = ticket_service.get_ticket_activity(tid)
        self.assertEqual(len(act_same), 1)

        # Updating to In Progress should add activity and preserve description
        updated = ticket_service.update_ticket_status(tid, "In Progress")
        self.assertEqual(updated["status"], "In Progress")
        self.assertEqual(updated["description"], original_desc)
        self.assertGreaterEqual(updated["updated_at"], created["updated_at"])

        act2 = ticket_service.get_ticket_activity(tid)
        self.assertEqual(len(act2), 2)
        self.assertEqual(act2[1]["old_status"], "Open")
        self.assertEqual(act2[1]["new_status"], "In Progress")

    def test_07_admin_authorization_and_no_delete(self):
        # Ensure no delete function exists in ticket_service or admin
        self.assertFalse(hasattr(ticket_service, "delete_ticket"))
        self.assertFalse(hasattr(admin, "delete_ticket"))

        # Unauthorized admin operation must fail closed
        with patch.object(admin, "st", MagicMock(session_state={})):
            with self.assertRaises(PermissionError):
                admin.require_admin()
            with self.assertRaises(PermissionError):
                admin.admin_update_status("TKT-ANY", "Closed")

    def test_08_customer_cannot_update_status_via_ai_tools(self):
        # Verify AI assistant only exposes create and track tools, not update/delete
        self.assertTrue(callable(ai_assistant.create_support_ticket_tool))
        self.assertTrue(callable(ai_assistant.track_support_ticket_tool))
        self.assertFalse(hasattr(ai_assistant, "update_ticket_status_tool"))

    def test_09_gemini_tool_calling_and_error_handling(self):
        # Test tracking tool directly
        created = ticket_service.create_ticket(
            customer_name="AI Tool User",
            customer_email="aitool@example.com",
            subject="Software Crash",
            description="App crashes on startup.",
            category="Software",
        )
        tid = created["ticket_id"]
        self.created_ticket_ids.append(tid)

        track_res = ai_assistant.track_support_ticket_tool(tid)
        self.assertTrue(track_res["found"])
        self.assertEqual(track_res["ticket_id"], tid)
        self.assertNotIn("customer_email", track_res)
        self.assertNotIn("customer_name", track_res)

        # Test Gemini API failure handling
        with patch.object(
            ai_assistant,
            "get_gemini_client",
            side_effect=genai_errors.APIError(429, {"error": {"message": "Rate limit"}}),
        ):
            reply, _ = ai_assistant.run_chat_turn([], "Hello")
            self.assertIn("rate limit", reply.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
