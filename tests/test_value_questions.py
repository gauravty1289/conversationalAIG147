"""Short value requests must retrieve the named test from the active report."""
import unittest
from test_conversation_memory import manager


class ValueQuestionTests(unittest.TestCase):
    def test_short_value_requests_use_selected_report(self):
        c = manager()
        for report, expected in [("LAB1001", 5.8), ("LAB1002", 2.1)]:
            c.handle_message("Use report " + report)
            c.handle_message("What is my haemoglobin value?")
            for question in ["tsh report value", "TSH value", "TSH result", "show TSH level", "What is TSH report value?"]:
                with self.subTest(report=report, question=question):
                    r = c.handle_message(question)
                    self.assertEqual(r["intent"], "TEST_VALUE")
                    self.assertEqual(r["status"], "success")
                    self.assertEqual(r["data"]["value"], expected)
                    self.assertEqual(r["data"]["test_name"], "TSH")
                    self.assertEqual(r["report_id"], report)

    def test_value_followups_reuse_current_test(self):
        c = manager()
        c.handle_message("Use report LAB1001")
        c.handle_message("What is TSH?")
        for question in ["its value", "what is its value?", "show its result", "that test's value", "value", "its range"]:
            with self.subTest(question=question):
                r = c.handle_message(question)
                self.assertEqual(r["status"], "success")
                self.assertEqual(r["test_name"], "TSH")
                self.assertEqual(r["data"]["value"], 5.8)
        c.handle_message("What is haemoglobin?")
        r = c.handle_message("its value")
        self.assertEqual(r["test_name"], "Haemoglobin")
        self.assertEqual(r["data"]["value"], 13.5)

    def test_value_followup_without_test_asks_for_one(self):
        c = manager()
        c.handle_message("Use report LAB1001")
        self.assertEqual(c.handle_message("its value")["status"], "needs_clarification")
        r = c.handle_message("TSH")
        self.assertEqual(r["data"]["value"], 5.8)

    def test_missing_report_clarifies_and_other_intents_still_work(self):
        c = manager()
        self.assertEqual(c.handle_message("TSH report value")["status"], "needs_clarification")
        r = c.handle_message("LAB1001")
        self.assertEqual(r["data"]["value"], 5.8)
        self.assertEqual(c.handle_message("TSH range")["intent"], "REFERENCE_RANGE")
        self.assertEqual(c.handle_message("What is TSH?")["intent"], "TEST_DEFINITION")
        self.assertEqual(c.handle_message("Explain my TSH result")["intent"], "RESULT_EXPLANATION")


if __name__ == "__main__":
    unittest.main()
