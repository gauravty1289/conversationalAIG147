"""Regression tests for rule-based conversation context across turns."""

import unittest

from services.conversation_manager import ConversationManager
from services.explanation_service import ExplanationService
from services.intent_service import IntentDetectionService
from services.report_service import LabReportService


def manager():
    return ConversationManager(
        IntentDetectionService(), LabReportService(), ExplanationService()
    )


class ConversationMemoryTests(unittest.TestCase):
    def setUp(self):
        self.conversation = manager()

    def test_notebook_flow_remembers_report_and_test(self):
        questions = [
            "What is my TSH value in LAB1001?",
            "What does that mean?",
            "Is it within the normal range?",
            "What is my haemoglobin value?",
            "Show my report summary",
        ]
        responses = [self.conversation.handle_message(q) for q in questions]
        self.assertTrue(all(r["status"] == "success" for r in responses))
        self.assertEqual(responses[1]["test_name"], "TSH")
        self.assertEqual(responses[2]["intent"], "RANGE_COMPARISON")
        self.assertEqual(responses[3]["report_id"], "LAB1001")
        self.assertEqual(len(self.conversation.get_history()), 5)

    def test_report_clarification_resumes_original_question(self):
        first = self.conversation.handle_message("What is my TSH value?")
        self.assertEqual(first["status"], "needs_clarification")
        result = self.conversation.handle_message("LAB1001")
        self.assertEqual(result["intent"], "TEST_VALUE")
        self.assertEqual(result["data"]["test_name"], "TSH")
        self.assertEqual(result["status"], "success")

    def test_test_clarification_resumes_range_question(self):
        self.conversation.handle_message("Use report LAB1001")
        self.assertEqual(self.conversation.handle_message("Is it normal?")["status"], "needs_clarification")
        result = self.conversation.handle_message("TSH")
        self.assertEqual(result["intent"], "RANGE_COMPARISON")
        self.assertEqual(result["explanation"]["classification"], "ABOVE_RANGE")

    def test_failed_switch_keeps_previous_context(self):
        self.conversation.handle_message("What is my TSH value in LAB1001?")
        self.assertEqual(self.conversation.handle_message("Use report LAB9999")["status"], "error")
        result = self.conversation.handle_message("What does that mean?")
        self.assertEqual(result["report_id"], "LAB1001")
        self.assertEqual(result["test_name"], "TSH")
        self.assertEqual(result["status"], "success")

    def test_new_report_clears_previous_test(self):
        self.conversation.handle_message("What is my TSH value in LAB1001?")
        # Choose another real report from the synthetic dataset.
        reports = self.conversation.report_service._reports
        other = next(r["report_id"] for r in reports if r["report_id"] != "LAB1001")
        self.assertEqual(self.conversation.handle_message(f"Use report {other}")["status"], "success")
        self.assertIsNone(self.conversation.get_context()["current_test"])
        self.assertEqual(self.conversation.handle_message("Is it normal?")["status"], "needs_clarification")

    def test_snapshots_reset_and_separate_conversations(self):
        result = self.conversation.handle_message("What is my TSH value in LAB1001?")
        result["data"]["value"] = -1
        context = self.conversation.get_context()
        self.assertNotEqual(context["last_response"]["data"]["value"], -1)
        context["last_response"]["data"]["value"] = -2
        self.assertNotEqual(self.conversation.get_context()["last_response"]["data"]["value"], -2)
        history = self.conversation.get_history()
        history.clear()
        self.assertEqual(len(self.conversation.get_history()), 1)
        self.assertIsNone(manager().get_context()["current_report_id"])
        self.conversation.reset_conversation()
        self.assertEqual(self.conversation.get_history(), [])
        self.assertIsNone(self.conversation.memory.pending_request)
        self.assertTrue(all(v is None for v in self.conversation.get_context().values()))

    def test_explicit_question_replaces_pending_request(self):
        self.conversation.handle_message("What is my TSH value?")
        result = self.conversation.handle_message("Show my report summary in LAB1001")
        self.assertEqual(result["intent"], "REPORT_SUMMARY")
        self.assertEqual(result["status"], "success")
        self.assertIsNone(self.conversation.memory.pending_request)


if __name__ == "__main__":
    unittest.main()
