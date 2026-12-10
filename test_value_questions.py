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
