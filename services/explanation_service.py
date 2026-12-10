from datetime import datetime


class ExplanationService:

    def __init__(self):
        """Initialize the explanation service."""

        self.disclaimer = (
            "This explanation is for educational purposes only. "
            "It is not a medical diagnosis or a substitute for "
            "advice from a qualified healthcare professional."
        )

    # --------------------------------------------------
    # 1. Safely retrieve a value from possible field names
    # --------------------------------------------------

    @staticmethod
    def get_field(data, possible_names, default=None):
        """
        Return the first matching field from a dictionary.

        This supports small differences in field naming
        between report-service implementations.
        """

        if not isinstance(data, dict):
            return default

        for name in possible_names:
            if name in data and data[name] is not None:
                return data[name]

        return default

    # --------------------------------------------------
    # 2. Extract result and reference-range information
    # --------------------------------------------------

    def extract_lab_data(self, retrieved_data):
        """
        Extract test value, unit, and reference limits.

        Expected input is the dictionary returned by:
        report_service.get_result_with_reference()
        """

        if not isinstance(retrieved_data, dict):
            raise ValueError("Retrieved laboratory data must be a dictionary.")

        # Some services return nested result and reference objects.
        result = self.get_field(
            retrieved_data,
            ["result", "test_result", "lab_result"],
            retrieved_data
        )

        reference = self.get_field(
            retrieved_data,
            ["reference_range", "reference", "range"],
            {}
        )

        if not isinstance(result, dict):
            result = retrieved_data

        if not isinstance(reference, dict):
            reference = {}

        test_name = self.get_field(
            result,
            ["test_name", "name", "test"],
            self.get_field(
                retrieved_data,
                ["test_name", "name"],
                "Laboratory test"
            )
        )

        value = self.get_field(
            result,
            ["value", "result_value", "measured_value"],
            self.get_field(
                retrieved_data,
                ["value", "result_value", "measured_value"]
            )
        )

        unit = self.get_field(
            result,
            ["unit", "units"],
            self.get_field(
                reference,
                ["unit", "units"],
                self.get_field(retrieved_data, ["unit", "units"], "")
            )
        )

        lower = self.get_field(
            reference,
            ["lower", "lower_bound", "min", "minimum", "low"],
            self.get_field(
                retrieved_data,
                ["lower", "lower_bound", "min", "minimum"]
            )
        )

        upper = self.get_field(
            reference,
            ["upper", "upper_bound", "max", "maximum", "high"],
            self.get_field(
                retrieved_data,
                ["upper", "upper_bound", "max", "maximum"]
            )
        )

        reference_id = self.get_field(
            reference,
            ["reference_range_id", "range_id", "id"],
            self.get_field(
                retrieved_data,
                ["reference_range_id", "range_id"]
            )
        )

        return {
            "test_name": test_name,
            "value": value,
            "unit": unit,
            "lower": lower,
            "upper": upper,
            "reference_id": reference_id
        }

    # --------------------------------------------------
    # 3. Compare result against reference range
    # --------------------------------------------------

    @staticmethod
    def compare_value(value, lower, upper):
        """
        Classify a numeric result against inclusive limits.

        Returns:
        BELOW_RANGE, WITHIN_RANGE, ABOVE_RANGE, or UNAVAILABLE.
        """

        if value is None or lower is None or upper is None:
            return "UNAVAILABLE"

        try:
            value = float(value)
            lower = float(lower)
            upper = float(upper)

        except (ValueError, TypeError):
            return "UNAVAILABLE"

        if lower > upper:
            return "UNAVAILABLE"

        if value < lower:
            return "BELOW_RANGE"

        if value > upper:
            return "ABOVE_RANGE"

        return "WITHIN_RANGE"

    # --------------------------------------------------
    # 4. Generate a simple explanation
    # --------------------------------------------------

    def explain_test_result(self, retrieved_data):
        """
        Generate a human-readable explanation for one test.
        """

        try:
            lab_data = self.extract_lab_data(retrieved_data)

        except ValueError as error:
            return {
                "status": "error",
                "message": str(error)
            }

        test_name = lab_data["test_name"]
        value = lab_data["value"]
        unit = lab_data["unit"]
        lower = lab_data["lower"]
        upper = lab_data["upper"]

        if value is None:
            return {
                "status": "incomplete_data",
                "test_name": test_name,
                "message": (
                    f"The result value for {test_name} is not available."
                ),
                "disclaimer": self.disclaimer
            }

        try:
            numeric_value = float(value)

        except (ValueError, TypeError):
            return {
                "status": "incomplete_data",
                "test_name": test_name,
                "message": "The result value is not numeric.",
                "disclaimer": self.disclaimer
            }

        if not unit:
            unit = ""

        result_text = f"{numeric_value:g} {unit}".strip()

        # Check whether reference limits are available.
        if lower is None or upper is None:

            return {
                "status": "incomplete_data",
                "test_name": test_name,
                "value": numeric_value,
                "unit": unit,
                "classification": "UNAVAILABLE",
                "message": (
                    f"Your {test_name} result is {result_text}. "
                    "A complete reference range was not available, "
                    "so I cannot compare this result with a range."
                ),
                "disclaimer": self.disclaimer
            }

        classification = self.compare_value(
            numeric_value,
            lower,
            upper
        )

        if classification == "UNAVAILABLE":

            return {
                "status": "incomplete_data",
                "test_name": test_name,
                "value": numeric_value,
                "unit": unit,
                "classification": classification,
                "message": (
                    "The reference range could not be validated. "
                    "Please check the supplied dataset."
                ),
                "disclaimer": self.disclaimer
            }

        range_text = f"{lower}–{upper} {unit}".strip()

        if classification == "BELOW_RANGE":

            interpretation = (
                "Your result is below the supplied reference range."
            )

        elif classification == "ABOVE_RANGE":

            interpretation = (
                "Your result is above the supplied reference range."
            )

        else:

            interpretation = (
                "Your result is within the supplied reference range."
            )

        message = (
            f"Your {test_name} result is {result_text}. "
            f"The supplied reference range is {range_text}. "
            f"{interpretation} "
            "This comparison alone does not establish a diagnosis."
        )

        return {
            "status": "success",
            "test_name": test_name,
            "value": numeric_value,
            "unit": unit,
            "reference_range": {
                "lower": lower,
                "upper": upper,
                "unit": unit
            },
            "reference_id": lab_data["reference_id"],
            "classification": classification,
            "message": message,
            "disclaimer": self.disclaimer
        }

    # --------------------------------------------------
    # 5. Generate a report summary
    # --------------------------------------------------

    def explain_report(self, report_data):
        """
        Explain multiple test results from a retrieved report.

        Accepts a list of test-result dictionaries or a report
        dictionary containing a list under a recognised key.
        """

        if isinstance(report_data, list):
            results = report_data

        elif isinstance(report_data, dict):

            results = self.get_field(
                report_data,
                ["results", "test_results", "tests", "data"],
                None
            )

            if results is None and self.get_field(
                report_data,
                ["value", "result_value", "measured_value"]
            ) is not None:
                results = [report_data]

        else:
            results = None

        if not isinstance(results, list):

            return {
                "status": "error",
                "message": (
                    "Could not find a list of test results in the report."
                )
            }

        explanations = []

        for item in results:

            explanation = self.explain_test_result(item)

            explanations.append(explanation)

        successful = [
            item for item in explanations
            if item.get("classification") in [
                "BELOW_RANGE",
                "WITHIN_RANGE",
                "ABOVE_RANGE"
            ]
        ]

        summary = {
            "total_tests": len(explanations),
            "below_range": sum(
                item.get("classification") == "BELOW_RANGE"
                for item in explanations
            ),
            "within_range": sum(
                item.get("classification") == "WITHIN_RANGE"
                for item in explanations
            ),
            "above_range": sum(
                item.get("classification") == "ABOVE_RANGE"
                for item in explanations
            ),
            "unavailable": sum(
                item.get("classification") == "UNAVAILABLE"
                for item in explanations
            )
        }

        return {
            "status": "success",
            "summary": summary,
            "explanations": explanations,
            "disclaimer": self.disclaimer
        }

    # --------------------------------------------------
    # 6. Generate source information
    # --------------------------------------------------

    def get_source_information(self, explanation):
        """
        Return available source information for traceability.

        This method does not invent a source or reference ID.
        """

        if not isinstance(explanation, dict):
            return {}

        return {
            "test_name": explanation.get("test_name"),
            "reference_range": explanation.get("reference_range"),
            "reference_id": explanation.get("reference_id"),
            "source": "Synthetic project reference_ranges.json",
            "generated_at": datetime.now().isoformat()
        }
