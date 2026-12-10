"""Deterministic safety and validation rules for the assignment assistant.

Rules cover common phrases, not unrestricted natural-language understanding.
No model, external API, diagnosis, or prescription is involved.
"""

import re

from services.report_service import (
    ReferenceRangeNotFoundError, TestNotFoundError,
)


class SafetyService:
    """Check requests before retrieval and explain unavailable data safely."""

    def check_request(self, message, intent):
        """Return a refusal for diagnosis/medicine requests, otherwise None."""
        text = message.lower()
        diagnosis = r"\b(diagnos\w*|do i have|what disease|am i suffering|have i got)\b"
        medicine = (
            r"\b(medicin\w*|medicat\w*|prescrib\w*|dosage|dose|drug|drugs)\b"
            r"|\b(should i|can i) take\b"
        )
        # Check the original text even if intent matching chose another task.
        if intent == "MEDICATION_REQUEST" or re.search(medicine, text):
            return {
                "status": "unsupported_request",
                "intent": "MEDICATION_REQUEST",
                "message": "I cannot prescribe medicines or recommend doses. Please ask a qualified healthcare professional. I can explain the values and reference ranges in your laboratory report.",
            }
        if intent == "DIAGNOSIS_REQUEST" or re.search(diagnosis, text):
            return {
                "status": "unsupported_request",
                "intent": "DIAGNOSIS_REQUEST",
                "message": "I cannot diagnose a condition from laboratory results. Please discuss diagnosis with a qualified healthcare professional. I can explain your report values and supplied reference ranges.",
            }
        return None

    @staticmethod
    def correction_text(message):
        """Extract the replacement from explicit corrections; never edit lab values.

        Examples: 'Actually haemoglobin', 'I meant LAB1002',
        'Not TSH, haemoglobin instead'.
        """
        match = re.search(
            r"\b(?:i meant|actually|sorry[, ]+i meant|correction[: ]+|change (?:it|that) to)\s*[:,]?\s*(.+)",
            message, re.IGNORECASE,
        )
        if match:
            return match.group(1).strip()
        match = re.match(r"\s*not\b.+?[,;]\s*(.+)", message, re.IGNORECASE)
        if match:
            return re.sub(r"\s+instead[.!?]*$", "", match.group(1), flags=re.IGNORECASE)
        return None

    @staticmethod
    def ambiguity(message, tests):
        """Ask rather than select the first of several plausible tests."""
        if len(tests) > 1:
            return {
                "status": "needs_clarification",
                "message": "Which test should I use: " + ", ".join(tests) + "? Please choose one test.",
                "candidates": list(tests),
            }
        if not tests and re.search(r"\b(blood count|thyroid|blood test)\b", message, re.IGNORECASE):
            return {
                "status": "needs_clarification",
                "message": "Please give the specific test name, such as TSH, Haemoglobin, White Blood Cell Count, or Platelet Count.",
            }
        return None

    @staticmethod
    def scope_response():
        return {
            "status": "unknown_intent",
            "message": "I can explain laboratory report values, test descriptions, supplied reference ranges, and report summaries. Please ask a question about a laboratory report.",
        }

    @staticmethod
    def retrieval_error(error, report_id, test_name):
        """Translate known missing-data errors without supplying invented facts."""
        if isinstance(error, TestNotFoundError):
            return {
                "status": "unavailable",
                "message": f"The test '{test_name}' is unavailable in report {report_id}. Please choose a test included in that report.",
            }
        if isinstance(error, ReferenceRangeNotFoundError):
            return {
                "status": "incomplete_data",
                "message": f"The reference range for {test_name} is unavailable in the supplied data. I cannot compare this result with a range or invent one.",
            }
        return {"status": "error", "message": str(error)}
