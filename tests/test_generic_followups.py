"""Exercise follow-up tasks against several tests, not just TSH."""
import unittest
from test_conversation_memory import manager


class GenericFollowUpTests(unittest.TestCase):
    def test_generic_tasks_across_multiple_tests(self):
        for name in ["TSH", "Haemoglobin", "Creatinine", "Sodium"]:
            c = manager()
            c.handle_message("Use report LAB1001")
            c.handle_message("What is " + name + "?")
            for question, intent in [
                ("its value", "TEST_VALUE"),
                ("what's its value?", "TEST_VALUE"),
                ("show its range", "REFERENCE_RANGE"),
                ("what are its thresholds?", "RANGE_THRESHOLDS"),
                ("is that high?", "RANGE_COMPARISON"),
                ("what does it mean?", "RESULT_EXPLANATION"),
                ("explain it", "RESULT_EXPLANATION"),
                ("tell me more", "RESULT_EXPLANATION"),
                ("why?", "RESULT_EXPLANATION"),
                ("its definition", "TEST_DEFINITION"),
                ("repeat that", "TEST_DEFINITION"),
            ]:
                with self.subTest(test=name, question=question):
                    r = c.handle_message(question)
                    self.assertEqual(r["status"], "success")
                    self.assertEqual(r["test_name"], name)
                    self.assertEqual(r["intent"], intent)

    def test_new_test_inherits_task_then_becomes_followup_subject(self):
        for first, expected in [("TSH range", "REFERENCE_RANGE"), ("TSH value", "TEST_VALUE"), ("What is TSH?", "TEST_DEFINITION")]:
            with self.subTest(first=first):
                c = manager()
                c.handle_message("Use report LAB1001")
                c.handle_message(first)
                r = c.handle_message("and haemoglobin?")
                self.assertEqual(r["intent"], expected)
                self.assertEqual(r["test_name"], "Haemoglobin")
                r = c.handle_message("its value")
                self.assertEqual(r["data"]["value"], 13.5)

    def test_no_test_and_reset_ask_for_clarification(self):
        c = manager()
        c.handle_message("Use report LAB1001")
        for question in ["its value", "explain it", "its definition"]:
            self.assertEqual(c.handle_message(question)["status"], "needs_clarification")
        c.handle_message("What is TSH?")
        c.reset_conversation()
        self.assertEqual(c.handle_message("its value")["status"], "needs_clarification")


if __name__ == "__main__":
    unittest.main()
