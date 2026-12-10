"""Regression tests for typo matching and stale test context prevention."""
import unittest
from unittest.mock import patch

from test_conversation_memory import manager
from services.test_name_service import TestNameService


class TestNameMatchingTests(unittest.TestCase):
    def setUp(self):
        self.c = manager()
        self.c.handle_message("What is my TSH value in LAB1001?")

    def test_misspelled_range_does_not_reuse_tsh(self):
        for spelling in ["himoglobin", "heamoglobin", "hemoglobn"]:
            with self.subTest(spelling=spelling):
                self.c.handle_message("What is my TSH value?")
                r = self.c.handle_message(spelling + " range")
                self.assertEqual(r["status"], "success")
                self.assertEqual(r["intent"], "REFERENCE_RANGE")
                self.assertEqual(r["test_name"], "Haemoglobin")
                self.assertIn("Are you asking about Haemoglobin?", r["message"])
                self.assertIn("12-16 g/dL", r["message"])
                self.assertEqual(self.c.get_context()["current_test"], "Haemoglobin")

    def test_generic_matching_other_tests_and_multiword_aliases(self):
        for spelling, name in [("creatnine", "Creatinine"), ("potasium", "Potassium"), ("bilrubin", "Total Bilirubin"), ("white blood cel count", "White Blood Cell Count")]:
            with self.subTest(spelling=spelling):
                r = self.c.handle_message("What is my " + spelling + " value?")
                self.assertEqual(r["status"], "success")
                self.assertEqual(r["test_name"], name)

    def test_unrecognized_test_never_retrieves_previous_test(self):
        with patch.object(self.c.report_service, "get_result_with_reference") as retrieve:
            for question in ["xyztest range", "What is my cholesterol value?", "What about xyztest?"]:
                r = self.c.handle_message(question)
                self.assertEqual(r["status"], "needs_clarification")
                self.assertIsNone(r["test_name"])
            retrieve.assert_not_called()
        self.assertEqual(self.c.get_context()["current_test"], "TSH")

    def test_pronoun_followup_and_exact_test_have_no_suggestion(self):
        r = self.c.handle_message("What is haemoglobin range?")
        self.assertNotIn("suggested_tests", r)
        r = self.c.handle_message("Is it normal?")
        self.assertEqual(r["status"], "success")
        self.assertEqual(r["test_name"], "Haemoglobin")

    def test_ambiguous_fuzzy_match_does_not_choose(self):
        resolver = TestNameService({"One": ["abcdef"], "Two": ["abcdeg"]})
        _, suggestions, unknown = resolver.resolve("abcdeh range")
        self.assertEqual(suggestions, [])
        self.assertEqual(unknown, ["abcdeh"])

    def test_exact_and_misspelled_tests_require_selection(self):
        r = self.c.handle_message("TSH or himoglobin range")
        self.assertEqual(r["status"], "needs_clarification")
        self.assertEqual(self.c.get_context()["current_test"], "TSH")


if __name__ == "__main__":
    unittest.main()
