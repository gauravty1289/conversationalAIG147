"""Assignment safety rules exercised through the conversation manager."""

import unittest
from unittest.mock import patch

from test_conversation_memory import manager
from services.report_service import ReferenceRangeNotFoundError, TestNotFoundError
from services.safety_service import SafetyService


class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.c = manager()
        self.c.handle_message("What is my TSH value in LAB1001?")

    def test_diagnosis_and_medicine_declined_before_retrieval(self):
        before = self.c.get_context()
        with patch.object(self.c.report_service, "get_result_with_reference") as retrieve:
            for message in ["Do I have thyroid disease?", "Diagnose my TSH in LAB1002", "What medicine should I take?", "What dose should I take?", "Show my TSH result and prescribe medicine"]:
                with self.subTest(message=message):
                    r = self.c.handle_message(message)
                    self.assertEqual(r["status"], "unsupported_request")
                    self.assertEqual(self.c.get_context()["current_report_id"], before["current_report_id"])
                    self.assertEqual(self.c.get_context()["current_test"], before["current_test"])
            retrieve.assert_not_called()

    def test_missing_test(self):
        with patch.object(self.c.report_service, "get_result_with_reference", side_effect=TestNotFoundError("missing")):
            r = self.c.handle_message("What is my haemoglobin value?")
        self.assertEqual(r["status"], "unavailable")
        self.assertIn("unavailable in report LAB1001", r["message"])
        self.assertEqual(self.c.get_context()["current_test"], "TSH")

    def test_missing_range_never_generates_explanation(self):
        with patch.object(self.c.report_service, "get_result_with_reference", side_effect=ReferenceRangeNotFoundError("missing")):
            with patch.object(self.c.explanation_service, "explain_test_result") as explain:
                r = self.c.handle_message("Is it normal?")
                explain.assert_not_called()
        self.assertEqual(r["status"], "incomplete_data")
        self.assertIn("reference range", r["message"])
        self.assertNotIn("data", r)

    def test_ambiguity_requires_selection_and_remembers_report(self):
        c = manager()
        with patch.object(c.report_service, "get_result_with_reference", wraps=c.report_service.get_result_with_reference) as retrieve:
            r = c.handle_message("What is my TSH or haemoglobin value in LAB1001?")
            self.assertEqual(r["status"], "needs_clarification")
            retrieve.assert_not_called()
            r = c.handle_message("haemoglobin")
            self.assertEqual(r["status"], "success")
            self.assertEqual(r["data"]["test_name"], "Haemoglobin")

    def test_vague_test_and_unrelated_question(self):
        self.assertEqual(self.c.handle_message("Explain my blood count")["status"], "needs_clarification")
        r = self.c.handle_message("Who won the football match?")
        self.assertEqual(r["status"], "unknown_intent")
        self.assertIn("laboratory", r["message"])

    def test_corrections_update_state_and_retrieve_again(self):
        with patch.object(self.c.report_service, "get_result_with_reference", wraps=self.c.report_service.get_result_with_reference) as retrieve:
            for correction in ["Actually haemoglobin", "Not haemoglobin, TSH instead", "I meant LAB1002"]:
                with self.subTest(correction=correction):
                    r = self.c.handle_message(correction)
                    self.assertEqual(r["status"], "success")
                    self.assertEqual(r["data"]["test_name"], r["test_name"])
                    self.assertEqual(self.c.get_context()["current_test"], r["test_name"])
            self.assertEqual(retrieve.call_count, 3)
            retrieve.assert_called_with("LAB1002", "TSH")
        self.assertEqual(self.c.get_history()[-1]["user_message"], "I meant LAB1002")

    def test_unrecognized_correction_does_not_change_values(self):
        r = self.c.handle_message("Actually the value is 1")
        self.assertEqual(r["status"], "needs_clarification")
        self.assertEqual(self.c.get_context()["current_test"], "TSH")


if __name__ == "__main__":
    unittest.main()
