"""Differentiate definitions, reference intervals, and threshold questions."""
import unittest
from unittest.mock import patch
from test_conversation_memory import manager
from services.report_service import ReferenceRangeNotFoundError


class RangeQuestionTests(unittest.TestCase):
    def test_distinct_answers_and_contextual_thresholds(self):
        c = manager()
        c.handle_message("Use report LAB1001")
        definition = c.handle_message("What is TSH?")
        interval = c.handle_message("what is TSH range")
        thresholds = c.handle_message("What is the threshold of TSH Range")
        self.assertEqual(definition["intent"], "TEST_DEFINITION")
        self.assertEqual(interval["intent"], "REFERENCE_RANGE")
        self.assertEqual(thresholds["intent"], "RANGE_THRESHOLDS")
        self.assertIn("0.4-4 mIU/L", interval["message"])
        self.assertIn("lower threshold is 0.4", thresholds["message"])
        self.assertIn("upper threshold is 4", thresholds["message"])
        self.assertNotEqual(interval["message"], thresholds["message"])
        self.assertEqual(c.handle_message("What are the thresholds?")["test_name"], "TSH")
        self.assertEqual(c.handle_message("Is it within the normal range?")["intent"], "RANGE_COMPARISON")

    def test_range_clarification_and_missing_data(self):
        c = manager()
        self.assertEqual(c.handle_message("What is TSH range?")["status"], "needs_clarification")
        self.assertEqual(c.handle_message("LAB1001")["intent"], "REFERENCE_RANGE")
        with patch.object(c.report_service, "get_result_with_reference", side_effect=ReferenceRangeNotFoundError("missing")):
            r = c.handle_message("What are the TSH thresholds?")
        self.assertEqual(r["status"], "incomplete_data")
        self.assertNotIn("data", r)


if __name__ == "__main__":
    unittest.main()
