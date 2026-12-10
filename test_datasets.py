"""Check integrity and chat accessibility of the synthetic lab fixtures."""

import unittest

from services.intent_service import IntentDetectionService
from services.report_service import LabReportService, TestNotFoundError
from test_conversation_memory import manager


class DatasetTests(unittest.TestCase):
    def test_all_records_have_matching_ranges_units_names_and_flags(self):
        service = LabReportService()
        intent = IntentDetectionService()
        report_ids = [r["report_id"] for r in service._reports]
        range_ids = [r["reference_range_id"] for r in service._ranges]
        self.assertEqual(len(report_ids), len(set(report_ids)))
        self.assertEqual(len(range_ids), len(set(range_ids)))
        for report in service._reports:
            test_ids = [t["test_id"] for t in report["tests"]]
            self.assertEqual(len(test_ids), len(set(test_ids)))
            for test in report["tests"]:
                with self.subTest(report=report["report_id"], test=test["test_name"]):
                    ref = service.get_reference_range(test["reference_range_id"])
                    self.assertEqual(test["test_id"], ref["test_id"])
                    self.assertEqual(test["test_name"], ref["test_name"])
                    self.assertEqual(test["unit"], ref["unit"])
                    result = service.get_result_with_reference(report["report_id"], test["test_name"])
                    self.assertEqual(result["status"], test["reported_flag"])
                    self.assertEqual(intent.extract_tests(test["test_name"]), [test["test_name"]])

    def test_new_tests_can_be_queried_and_followed_up(self):
        c = manager()
        for name in ["HbA1c", "creatinine", "sodium", "ALT", "Free T4", "MCV"]:
            with self.subTest(test=name):
                r = c.handle_message(f"What is my {name} value in LAB1003?")
                self.assertEqual(r["status"], "success")
                follow = c.handle_message("Is it normal?")
                self.assertEqual(follow["test_name"], r["test_name"])
                self.assertEqual(follow["status"], "success")
        for result in c.report_service.get_report_with_references("LAB1004"):
            self.assertEqual(result["status"], "within_range")
        with self.assertRaises(TestNotFoundError):
            c.report_service.get_test_result("LAB1006", "TSH")


if __name__ == "__main__":
    unittest.main()
