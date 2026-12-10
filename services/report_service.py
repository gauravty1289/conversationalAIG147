from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Optional


class DataServiceError(Exception):
    """Base exception for report/reference data errors."""


class ReportNotFoundError(DataServiceError):
    """Raised when the requested report ID does not exist."""


class TestNotFoundError(DataServiceError):
    """Raised when a requested test is not present in a report."""


class ReferenceRangeNotFoundError(DataServiceError):
    """Raised when a test has no matching reference-range entry."""


class InvalidDatasetError(DataServiceError):
    """Raised when a JSON dataset is missing required structure."""


def _normalise(value: str) -> str:
    """Normalise names/IDs for case-insensitive, punctuation-tolerant matching."""
    return re.sub(r"[^a-z0-9]+", "", str(value).strip().lower())


def _default_data_path(filename: str) -> Path:
 
    project_root = Path(__file__).resolve().parent.parent
    candidates = [
        project_root / "data" / filename,
        project_root / filename,
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    # Return the recommended path so the resulting error is actionable.
    return candidates[0]


def _load_json(path: str | Path) -> dict[str, Any]:
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(
            f"Dataset file not found: {file_path}. "
            "Check the path or place the JSON file in the data/ folder."
        )

    try:
        with file_path.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except json.JSONDecodeError as exc:
        raise InvalidDatasetError(
            f"Invalid JSON in {file_path} at line {exc.lineno}, "
            f"column {exc.colno}: {exc.msg}"
        ) from exc

    if not isinstance(data, dict):
        raise InvalidDatasetError(f"{file_path} must contain a JSON object.")
    return data


class LabReportService:
    """Loads synthetic lab reports and retrieves their test/reference data."""

    def __init__(
        self,
        reports_path: str | Path | None = None,
        reference_ranges_path: str | Path | None = None,
    ) -> None:
        self.reports_path = Path(
            reports_path or _default_data_path("lab_reports.json")
        )
        self.reference_ranges_path = Path(
            reference_ranges_path or _default_data_path("reference_ranges.json")
        )

        self._reports_data = _load_json(self.reports_path)
        self._ranges_data = _load_json(self.reference_ranges_path)

        self._reports = self._reports_data.get("reports")
        self._ranges = self._ranges_data.get("reference_ranges")

        if not isinstance(self._reports, list):
            raise InvalidDatasetError(
                "lab_reports.json must contain a 'reports' list."
            )
        if not isinstance(self._ranges, list):
            raise InvalidDatasetError(
                "reference_ranges.json must contain a 'reference_ranges' list."
            )

    def load_report(self, report_id: str) -> dict[str, Any]:
        """Return one report by report_id, matching IDs case-insensitively."""
        if not report_id or not str(report_id).strip():
            raise ValueError("report_id cannot be empty.")

        wanted = _normalise(report_id)
        for report in self._reports:
            if _normalise(report.get("report_id", "")) == wanted:
                return report

        raise ReportNotFoundError(f"No report found for ID '{report_id}'.")

    def get_all_results(self, report_id: str) -> list[dict[str, Any]]:
        """Return all test records for a report."""
        report = self.load_report(report_id)
        tests = report.get("tests", [])
        if not isinstance(tests, list):
            raise InvalidDatasetError(
                f"Report '{report_id}' has an invalid 'tests' field."
            )
        return tests

    def get_test_result(
        self, report_id: str, test_name: str
    ) -> dict[str, Any]:
        """
        Find one test by test name or test_id.
        Matching ignores case, spaces, hyphens and punctuation.
        """
        if not test_name or not str(test_name).strip():
            raise ValueError("test_name cannot be empty.")

        wanted = _normalise(test_name)
        for test in self.get_all_results(report_id):
            candidates = (
                test.get("test_name", ""),
                test.get("test_id", ""),
            )
            if any(_normalise(candidate) == wanted for candidate in candidates):
                return test

        available = [
            test.get("test_name", test.get("test_id", "Unknown"))
            for test in self.get_all_results(report_id)
        ]
        raise TestNotFoundError(
            f"Test '{test_name}' was not found in report '{report_id}'. "
            f"Available tests: {', '.join(available) or 'none'}."
        )

    def get_reference_range(
        self, reference_range_id: str
    ) -> dict[str, Any]:
        """Return the guide entry matching a reference_range_id."""
        if not reference_range_id:
            raise ReferenceRangeNotFoundError(
                "The report does not contain a reference_range_id."
            )

        wanted = _normalise(reference_range_id)
        for item in self._ranges:
            if _normalise(item.get("reference_range_id", "")) == wanted:
                return item

        raise ReferenceRangeNotFoundError(
            f"No reference range found for ID '{reference_range_id}'."
        )

    @staticmethod
    def compare_result(value: float, lower: float, upper: float) -> str:
        """
        Compare a numeric result with inclusive boundaries.
        Values equal to either boundary are considered within range.
        """
        if lower > upper:
            raise ValueError("lower bound cannot be greater than upper bound.")
        if value < lower:
            return "below_range"
        if value > upper:
            return "above_range"
        return "within_range"

    def get_result_with_reference(
        self, report_id: str, test_name: str
    ) -> dict[str, Any]:
        """
        Return a test result enriched with its guide entry and computed status.

        The status is computed from the numeric value and guide bounds. The
        report's pre-filled reported_flag is retained separately for auditing.
        """
        result = self.get_test_result(report_id, test_name)
        range_id = result.get("reference_range_id")
        reference = self.get_reference_range(range_id)

        if "value" not in result:
            raise InvalidDatasetError(
                f"Test '{result.get('test_name', test_name)}' has no numeric value."
            )

        try:
            value = float(result["value"])
            lower = float(reference["lower_bound"])
            upper = float(reference["upper_bound"])
        except (KeyError, TypeError, ValueError) as exc:
            raise InvalidDatasetError(
                f"Invalid numeric value or bounds for test '{test_name}'."
            ) from exc

        report_unit = result.get("unit")
        guide_unit = reference.get("unit")
        if report_unit and guide_unit and _normalise(report_unit) != _normalise(guide_unit):
            raise InvalidDatasetError(
                f"Unit mismatch for '{test_name}': report uses '{report_unit}' "
                f"but guide uses '{guide_unit}'. No comparison was made."
            )

        computed_status = self.compare_result(value, lower, upper)

        return {
            "report_id": report_id,
            "test_id": result.get("test_id"),
            "test_name": result.get("test_name"),
            "value": result["value"],
            "unit": report_unit or guide_unit,
            "reference_range": {
                "id": reference.get("reference_range_id"),
                "lower_bound": lower,
                "upper_bound": upper,
                "unit": guide_unit,
                "population": reference.get("population"),
            },
            "status": computed_status,
            "reported_flag": result.get("reported_flag"),
            "description": reference.get("description"),
            "citation": reference.get("source"),
        }

    def get_report_with_references(self, report_id: str) -> list[dict[str, Any]]:
        """
        Enrich every test in a report.

        If a particular test has no matching guide entry, its error is returned
        for that test instead of preventing other tests from being retrieved.
        """
        enriched = []
        for test in self.get_all_results(report_id):
            test_name = test.get("test_name") or test.get("test_id") or "Unknown"
            try:
                enriched.append(
                    self.get_result_with_reference(report_id, test_name)
                )
            except DataServiceError as exc:
                enriched.append({
                    "report_id": report_id,
                    "test_name": test_name,
                    "error": str(exc),
                })
        return enriched


# Convenience functions for simple use without managing a service instance.
def load_report(report_id: str) -> dict[str, Any]:
    return LabReportService().load_report(report_id)


def get_test_result(report_id: str, test_name: str) -> dict[str, Any]:
    return LabReportService().get_test_result(report_id, test_name)


def get_all_results(report_id: str) -> list[dict[str, Any]]:
    return LabReportService().get_all_results(report_id)


def get_reference_range(reference_range_id: str) -> dict[str, Any]:
    return LabReportService().get_reference_range(reference_range_id)


def compare_result(value: float, lower: float, upper: float) -> str:
    return LabReportService.compare_result(value, lower, upper)


if __name__ == "__main__":
    # Run: python services/report_service.py
    service = LabReportService()
    demo_report_id = "LAB1001"

    print(f"\nReport: {demo_report_id}")
    print("-" * 60)
    for item in service.get_report_with_references(demo_report_id):
        if "error" in item:
            print(f"{item['test_name']}: ERROR - {item['error']}")
            continue
        ref = item["reference_range"]
        print(
            f"{item['test_name']}: {item['value']} {item['unit']} | "
            f"Range: {ref['lower_bound']}-{ref['upper_bound']} {ref['unit']} | "
            f"Status: {item['status']}"
        )
        print(f"  Source: {item['citation']}")
