
import re
from services.follow_up_service import FollowUpService
from typing import Optional


class IntentDetectionService:

    def __init__(self, test_catalog=None):

        # Test names should match the supplied JSON datasets.
        self.test_catalog = test_catalog or {
            "Haemoglobin": [
                "haemoglobin", "hemoglobin", "hb"
            ],
            "White Blood Cell Count": [
                "white blood cell count", "wbc", "white blood cells"
            ],
            "Platelet Count": [
                "platelet count", "platelets", "plt"
            ],
            "TSH": [
                "tsh", "thyroid stimulating hormone"
            ],
            "Fasting Glucose": [
                "fasting glucose", "glucose", "blood sugar", "sugar"
            ]
        }

        # Additional synthetic tests used by the expanded coursework dataset.
        if test_catalog is None:
            self.test_catalog.update(
                {'HbA1c': ['hba1c', 'a1c', 'glycated haemoglobin', 'glycated hemoglobin'],
                 'Creatinine': ['creatinine', 'serum creatinine'],
                 'Urea': ['urea', 'blood urea'],
                 'Sodium': ['sodium', 'serum sodium'],
                 'Potassium': ['potassium', 'serum potassium'],
                 'Calcium': ['calcium', 'serum calcium'],
                 'ALT': ['alt', 'alanine aminotransferase', 'sgpt'],
                 'AST': ['ast', 'aspartate aminotransferase', 'sgot'],
                 'Total Bilirubin': ['total bilirubin', 'bilirubin'],
                 'Albumin': ['albumin', 'serum albumin'],
                 'Mean Corpuscular Volume': ['mean corpuscular volume', 'mcv'],
                 'Free T4': ['free t4', 'ft4', 'free thyroxine']}
            )

        # Keywords used to identify user intent.
        self.intent_patterns = {
            "DIAGNOSIS_REQUEST": [
                r"\bdo i have\b",
                r"\bdiagnos(?:e|is|ed)\b",
                r"\bwhat disease\b",
                r"\bdo these results mean i have\b"
            ],

            "MEDICATION_REQUEST": [
                r"\bwhich medicine\b",
                r"\bwhat medicine\b",
                r"\bwhich medication\b",
                r"\bwhat medication\b",
                r"\bwhat drug\b",
                r"\bmedicine should i take\b",
                r"\bshould i take\b"
            ],

            "SAVE_SUMMARY": [
                r"\bsave (?:the )?(?:summary|report)\b",
                r"\bstore (?:the )?(?:summary|report)\b",
                r"\bcreate (?:a )?summary\b"
            ],

            "REPORT_SUMMARY": [
                r"\bsummar(?:y|ise|ize)\b",
                r"\bentire report\b",
                r"\bwhole report\b",
                r"\ball (?:my )?results\b",
                r"\bcomplete report\b",
                r"\boverall report\b"
            ],

            "TEST_VALUE": [
                r"^(?:(?:what (?:is|was)|show(?: me)?|tell me) )?(?:(?:its|their|that|this|the|previous)(?: test(?:'s)?)? )?(?:value|result|level)s?[?.!]*$",
                r"\bwhat is my .* value\b",
                r"\bshow my .* result\b",
                r"\bmy .* level\b",
                r"\bhow much .* do i have\b",
                r"\bwhat was my\b"
            ],
            
            "RANGE_THRESHOLDS": [
                r"\bthresholds?\b",
                r"\bcut[ -]?offs?\b",
                r"\b(?:lower|upper) (?:limit|bound)\b"
            ],
            "REFERENCE_RANGE": [
                r"\b(?:what|show|tell|give).*\brange\b",
                r"\brange\b"
            ],
            "TEST_DEFINITION": [
                r"\bwhat is\b",
                r"\bwhat does .* mean\b",
                r"\bexplain .* test\b",
                r"\bmeaning of\b",
                r"\bdefine\b"
            ],

            "RANGE_COMPARISON": [
                r"\bis .* normal\b",
                r"\bis .* high\b",
                r"\bis .* low\b",
                r"\bwithin (?:the )?range\b",
                r"\bout of range\b",
                r"\babove range\b",
                r"\bbelow range\b"
            ],

            "RESULT_EXPLANATION": [
                r"\bwhy is\b",
                r"\bwhy does\b",
                r"\bexplain my\b",
                r"\bexplain the result\b",
                r"\bwhat does my result\b",
                r"\bwhat does this result\b",
                r"\bwhat does this value\b"
            ],

            "CHANGE_REPORT": [
                r"\buse report\b",
                r"\bswitch to report\b",
                r"\bchange report\b",
                r"\bselect report\b",
                r"\bload report\b",
                r"\buse lab\b"
            ]
        }

        self.priority = [
            "DIAGNOSIS_REQUEST",
            "MEDICATION_REQUEST",
            "CHANGE_REPORT",
            "SAVE_SUMMARY",
            "REPORT_SUMMARY",
            "TEST_VALUE",
            "RANGE_THRESHOLDS",
            "RANGE_COMPARISON",
            "REFERENCE_RANGE",
            "TEST_DEFINITION",
            "RESULT_EXPLANATION"
        ]

    @staticmethod
    def normalize(text: str) -> str:
        """Convert text to lowercase and normalize whitespace."""
        return re.sub(r"\s+", " ", text.lower().strip())

    def extract_report_id(self, text: str) -> Optional[str]:
        """Extract IDs such as LAB1001."""
        match = re.search(
            r"\bLAB[-_ ]?(\d+)\b",
            text,
            re.IGNORECASE
        )

        if match:
            return "LAB" + match.group(1)

        return None

    def extract_tests(self, text: str) -> list:
        """
        Extract all matching laboratory test names.

        Uses longest alias matching first to reduce overlapping matches.
        """
        normalized = self.normalize(text)
        matches = []

        for canonical_name, aliases in self.test_catalog.items():

            for alias in sorted(aliases, key=len, reverse=True):

                pattern = (
                    r"(?<![a-z0-9])"
                    + re.escape(alias.lower())
                    + r"(?![a-z0-9])"
                )

                if re.search(pattern, normalized):
                    matches.append(canonical_name)
                    break

        return matches

    def detect_intent(self, text: str) -> str:
        """Identify the primary intent using ordered rule matching."""

        normalized = self.normalize(text)

        for intent in self.priority:

            patterns = self.intent_patterns.get(intent, [])

            for pattern in patterns:
                if re.search(pattern, normalized):
                    return intent

        return "UNKNOWN"

    def detect_follow_up(
        self,
        text: str,
        context: Optional[dict] = None
    ) -> bool:
        """
        Detect contextual follow-up questions.

        Example:
            Previous question: Explain TSH.
            New question: What about haemoglobin?
        """

        if not context:
            return False

        normalized = self.normalize(text)

        follow_up_patterns = [
            r"^what about\b",
            r"^and\b",
            r"^how about\b",
            r"^what about the previous\b",
            r"^tell me more\b",
            r"^explain further\b",
            r"^why is that\b",
            r"^what does that mean\b",
            r"^can you elaborate\b"
        ]

        return any(
            re.search(pattern, normalized)
            for pattern in follow_up_patterns
        )

    def process(
        self,
        text: str,
        context: Optional[dict] = None
    ) -> dict:
        """
        Main entry point.

        Example context:
        {
            "report_id": "LAB1001",
            "current_test": "TSH",
            "previous_intent": "TEST_DEFINITION"
        }
        """

        if not isinstance(text, str) or not text.strip():
            return {
                "intent": "UNKNOWN",
                "report_id": None,
                "test_names": [],
                "entities": {},
                "confidence": 0.0,
                "requires_clarification": True,
                "message": "Please enter a question."
            }

        normalized = self.normalize(text)

        report_id = self.extract_report_id(text)
        test_names = self.extract_tests(text)

        # A report ID identifies the data; it does not imply a switch command.
        intent = self.detect_intent(text)
        contextual_intent = FollowUpService.detect(text, context, test_names)
        if contextual_intent and intent not in (
            "DIAGNOSIS_REQUEST", "MEDICATION_REQUEST", "CHANGE_REPORT",
            "SAVE_SUMMARY", "REPORT_SUMMARY"
        ):
            intent = contextual_intent
        # Short requests such as 'TSH report value' are valid value queries.
        # Keep explicit range, safety, and summary intents ahead of this rule.
        if (
            test_names
            and intent in ("UNKNOWN", "TEST_DEFINITION")
            and re.search(r"\b(?:values?|results?|levels?)\b", normalized)
            and not re.search(r"\b(?:mean|meaning|explain|why|range|thresholds?)\b", normalized)
        ):
            intent = "TEST_VALUE"
        if intent == "UNKNOWN" and report_id and not test_names:
            intent = "CHANGE_REPORT"
        if not contextual_intent and self.detect_follow_up(text, context) and intent in (
            "UNKNOWN", "TEST_DEFINITION"
        ):
            intent = "FOLLOW_UP"

        # A query explicitly naming multiple tests can be treated
        # as a multi-test explanation request.
        if len(test_names) > 1 and intent not in [
            "DIAGNOSIS_REQUEST",
            "MEDICATION_REQUEST",
            "CHANGE_REPORT",
            "SAVE_SUMMARY"
        ]:
            intent = "MULTI_TEST_EXPLANATION"

        # Use the report ID from context if no new ID was provided.
        if not report_id and context:
            report_id = context.get("current_report_id") or context.get("report_id")

        # If a follow-up contains no test name, reuse the current test.
        if (
            intent == "FOLLOW_UP"
            and not test_names
            and context
            and context.get("current_test")
        ):
            test_names = [context["current_test"]]

        # A summary request applies to the entire report.
        if intent == "REPORT_SUMMARY":
            test_names = []

        confidence = self.calculate_confidence(
            intent,
            test_names,
            report_id
        )

        requires_clarification = (
            intent == "UNKNOWN"
            or (
                intent in [
                    "TEST_DEFINITION",
                    "TEST_VALUE",
                    "RANGE_COMPARISON",
                    "REFERENCE_RANGE",
                    "RANGE_THRESHOLDS",
                    "RESULT_EXPLANATION"
                ]
                and not test_names
            )
            or (
                intent == "FOLLOW_UP"
                and not test_names
                and not (context and context.get("current_test"))
            )
        )

        return {
            "intent": intent,
            "report_id": report_id,
            "test_names": test_names,
            "entities": {
                "report_id": report_id,
                "tests": test_names
            },
            "confidence": confidence,
            "requires_clarification": requires_clarification,
            "message": (
                "Intent detected successfully."
                if not requires_clarification
                else "More information is required."
            )
        }

    @staticmethod
    def calculate_confidence(
        intent: str,
        tests: list,
        report_id: Optional[str]
    ) -> float:
        """Simple rule-based confidence indicator, not a model probability."""

        if intent == "UNKNOWN":
            return 0.0

        score = 0.60

        if tests:
            score += 0.20

        if report_id:
            score += 0.10

        if intent in [
            "DIAGNOSIS_REQUEST",
            "MEDICATION_REQUEST",
            "REPORT_SUMMARY",
            "CHANGE_REPORT"
        ]:
            score = max(score, 0.80)

        return round(min(score, 1.0), 2)


# --------------------------------------------------
# Standalone execution example
# --------------------------------------------------

if __name__ == "__main__":

    engine = IntentDetectionService()

    sample_questions = [
        "What is TSH?",
        "What is my TSH value?",
        "Is my TSH normal?",
        "Explain my entire report",
        "Why is my TSH high?",
        "Do I have thyroid disease?",
        "Use report LAB1002",
        "Explain my TSH and haemoglobin"
    ]

    for question in sample_questions:

        result = engine.process(question)

        print("\nQuestion:", question)
        print("Intent:", result["intent"])
        print("Tests:", result["test_names"])
        print("Report:", result["report_id"])
        print("Confidence:", result["confidence"])
