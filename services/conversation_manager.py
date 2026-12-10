from services.report_service import DataServiceError

from services.conversation_memory import ConversationMemory
from services.safety_service import SafetyService
from services.test_name_service import TestNameService


class ConversationManager:

    def __init__(
        self,
        intent_service,
        report_service,
        explanation_service,
        memory=None,
        safety_service=None
    ):
        """
        Initialize the conversation manager and its services.
        """

        self.safety_service = safety_service if safety_service is not None else SafetyService()
        self.intent_service = intent_service
        self.report_service = report_service
        self.explanation_service = explanation_service

        self.memory = memory if memory is not None else ConversationMemory()
        # Preserve the existing context/history interface for notebook users.
        self.context = self.memory.context
        self.history = self.memory.history

    # --------------------------------------------------
    # 1. Update conversation context
    # --------------------------------------------------

    def update_context(self, key, value):
        self.context[key] = value

    # --------------------------------------------------
    # 2. Reset conversation
    # --------------------------------------------------

    def reset_conversation(self):

        self.memory.reset()

        return {
            "status": "success",
            "message": "Conversation context has been reset."
        }

    # --------------------------------------------------
    # 3. Resolve report ID
    # --------------------------------------------------

    def resolve_report_id(self, detected_report_id):

        if detected_report_id:
            self.context["current_report_id"] = detected_report_id

        return self.context["current_report_id"]

    # --------------------------------------------------
    # 4. Resolve test name
    # --------------------------------------------------

    def resolve_test_name(self, detected_tests, intent):

        if detected_tests:
            test_name = detected_tests[0]
            self.context["current_test"] = test_name
            return test_name

        # Use the previous test for follow-up questions
        follow_up_intents = [
            "FOLLOW_UP",
            "TEST_DEFINITION",
            "RESULT_EXPLANATION",
            "RANGE_COMPARISON",
            "REFERENCE_RANGE",
            "RANGE_THRESHOLDS",
            "TEST_VALUE"
        ]

        if intent in follow_up_intents:
            return self.context["current_test"]

        return None

    # --------------------------------------------------
    # 5. Resolve follow-up questions
    # --------------------------------------------------

    def resolve_follow_up(self, user_message, intent_result):

        intent = intent_result.get("intent")
        tests = intent_result.get("test_names", [])

        # If the intent engine identifies a test, use it.
        if tests:
            self.context["current_test"] = tests[0]
            if intent == "FOLLOW_UP":
                intent_result["intent"] = "RESULT_EXPLANATION"
            return intent_result

        # Handle questions that refer to the previous test.
        follow_up_phrases = [
            "what does that mean",
            "what does it mean",
            "is that normal",
            "is it normal",
            "why is that",
            "tell me more",
            "explain more",
            "what about it",
            "and that",
            "how about that"
        ]

        message = user_message.lower().strip()

        is_follow_up = any(
            phrase in message for phrase in follow_up_phrases
        )

        if (
            is_follow_up
            and self.context["current_test"]
            and intent in ("UNKNOWN", "FOLLOW_UP", "TEST_DEFINITION")
        ):

            intent_result["intent"] = "RESULT_EXPLANATION"
            intent_result["test_names"] = [
                self.context["current_test"]
            ]

        return intent_result

    # --------------------------------------------------
    # 6. Save conversation history
    # --------------------------------------------------

    def save_history(self, user_message, response):

        self.memory.remember_turn(user_message, response)

    # --------------------------------------------------
    # 7. Main message handler
    # --------------------------------------------------

    def handle_message(self, user_message):

        if not isinstance(user_message, str) or not user_message.strip():

            return {
                "status": "error",
                "message": "Please enter a question."
            }

        original_message = user_message
        # Refusals precede correction parsing and all context changes.
        refusal = self.safety_service.check_request(user_message, None)
        if refusal:
            refusal.update(report_id=self.context["current_report_id"], test_name=None)
            self.memory.pending_request = None
            self.save_history(original_message, refusal)
            return refusal

        correction = self.safety_service.correction_text(user_message)
        if correction:
            user_message = correction

        # Resolve explicit misspellings before allowing contextual test reuse.
        user_message, spelling_suggestions, unknown_words = TestNameService(
            self.intent_service.test_catalog
        ).resolve(user_message)
        requested_intent = self.intent_service.detect_intent(user_message)
        test_intents = (
            "TEST_VALUE", "TEST_DEFINITION", "REFERENCE_RANGE",
            "RANGE_THRESHOLDS", "RANGE_COMPARISON", "RESULT_EXPLANATION"
        )
        if unknown_words and (
            requested_intent in test_intents
            or self.intent_service.extract_tests(user_message)
            or "range" in user_message.lower()
            or self.intent_service.detect_follow_up(user_message, self.context)
        ):
            response = {
                "status": "needs_clarification",
                "intent": requested_intent,
                "report_id": self.context["current_report_id"],
                "test_name": None,
                "message": "I could not confidently identify the test name: "
                    + ", ".join(unknown_words)
                    + ". Please enter a specific test name, for example Haemoglobin or TSH.",
            }
            self.memory.pending_request = {
                "intent": requested_intent if requested_intent in test_intents else "RESULT_EXPLANATION",
                "test_names": [],
            }
            self.save_history(original_message, response)
            return response

        # Step A: Detect intent
        intent_result = self.intent_service.process(
            user_message,
            context=self.context
        )

        if spelling_suggestions and intent_result.get("intent") == "UNKNOWN":
            intent_result["intent"] = "RESULT_EXPLANATION"
            intent_result["test_names"] = self.intent_service.extract_tests(user_message)

        # Resume only a short entity answer to our last clarification.
        # A fresh, explicit question always takes precedence.
        pending = self.memory.pending_request
        explicit_report = self.intent_service.extract_report_id(user_message)
        explicit_tests = self.intent_service.extract_tests(user_message)
        ambiguity = self.safety_service.ambiguity(user_message, explicit_tests)
        if ambiguity:
            # Do not overwrite the current test with an arbitrary first match.
            report_id = explicit_report or self.context["current_report_id"]
            ambiguity.update(intent="TEST_VALUE", report_id=report_id, test_name=None)
            self.memory.pending_request = {
                "intent": "RESULT_EXPLANATION", "test_names": []
            }
            # Keep a supplied report for the clarification, after validating it.
            if explicit_report:
                try:
                    self.report_service.load_report(explicit_report)
                except (DataServiceError, ValueError) as error:
                    ambiguity = self.safety_service.retrieval_error(error, explicit_report, None)
                    self.memory.pending_request = None
                else:
                    if explicit_report != self.context["current_report_id"]:
                        self.context["current_test"] = None
                    self.context["current_report_id"] = explicit_report
            self.save_history(original_message, ambiguity)
            return ambiguity

        if correction:
            if explicit_report or explicit_tests:
                intent_result["intent"] = "RESULT_EXPLANATION"
                # A report correction reuses the previous test intentionally.
                intent_result["test_names"] = explicit_tests or (
                    [self.context["current_test"]] if self.context["current_test"] else []
                )
            else:
                result = {
                    "status": "needs_clarification",
                    "message": "Please specify the corrected test name or report ID. Reported values cannot be changed through chat.",
                }
                self.save_history(original_message, result)
                return result

        entity_text = user_message.lower().strip().strip(".?!")
        report_only = explicit_report and entity_text.replace("-", "").replace("_", "").replace(" ", "") == explicit_report.lower()
        test_only = any(
            entity_text == alias.lower()
            for name in explicit_tests
            for alias in self.intent_service.test_catalog.get(name, [name])
        )
        if pending and not correction and (report_only or test_only):
            intent_result["intent"] = pending["intent"]
            intent_result["test_names"] = explicit_tests or pending["test_names"]
        elif pending:
            self.memory.pending_request = None

        previous_report = self.context["current_report_id"]
        previous_test = self.context["current_test"]
        # A different report must not inherit a test from the previous report.
        if explicit_report and explicit_report != previous_report:
            self.context["current_test"] = None
            if not explicit_tests and not correction and not (pending and report_only):
                intent_result["test_names"] = []

        # Step B: Resolve follow-up questions
        intent_result = self.resolve_follow_up(
            user_message,
            intent_result
        )

        intent = intent_result.get("intent", "UNKNOWN")

        # Step C: Resolve report ID
        report_id = self.resolve_report_id(
            intent_result.get("report_id")
        )

        # Step D: Resolve test name
        test_name = self.resolve_test_name(
            intent_result.get("test_names", []),
            intent
        )

        # Step E: Update last intent
        self.context["last_intent"] = intent

        # Step F: Route the request
        response = self.route_request(
            intent=intent,
            report_id=report_id,
            test_name=test_name,
            intent_result=intent_result
        )

        if spelling_suggestions:
            response["message"] = (
                "Are you asking about " + " or ".join(spelling_suggestions)
                + "? " + response["message"]
            )
            response["suggested_tests"] = spelling_suggestions

        # Step G: Save response in context and history
        response["intent"] = intent
        response["report_id"] = report_id
        response["test_name"] = test_name

        if response["status"] == "needs_clarification":
            self.memory.pending_request = {
                "intent": intent,
                "test_names": [test_name] if test_name else [],
            }
        else:
            self.memory.pending_request = None

        # Invalid report/test requests must not replace working context.
        if response["status"] in ("error", "unknown_intent", "unsupported_request", "unavailable"):
            self.context["current_report_id"] = previous_report
            self.context["current_test"] = previous_test

        self.save_history(original_message, response)

        return response

    # --------------------------------------------------
    # 8. Route request to appropriate service
    # --------------------------------------------------

    def route_request(
        self,
        intent,
        report_id,
        test_name,
        intent_result
    ):

        if intent in ("DIAGNOSIS_REQUEST", "MEDICATION_REQUEST"):
            return self.safety_service.check_request("", intent)

        if intent == "FOLLOW_UP":
            return {
                "status": "needs_clarification",
                "message": "Which laboratory test are you asking about?"
            }

        supported = (
            "CHANGE_REPORT", "REPORT_SUMMARY", "TEST_DEFINITION",
            "TEST_VALUE", "RESULT_EXPLANATION", "RANGE_COMPARISON",
            "REFERENCE_RANGE", "RANGE_THRESHOLDS"
        )
        if intent not in supported:
            return self.safety_service.scope_response()

        if not report_id:
            return {
                "status": "needs_clarification",
                "message": "Which laboratory report should I use? Please provide a report ID."
            }

        try:
            if intent == "CHANGE_REPORT":
                self.report_service.load_report(report_id)
                return {
                    "status": "success",
                    "message": f"Active report changed to {report_id}."
                }

            if intent == "REPORT_SUMMARY":
                data = self.report_service.get_report_with_references(report_id)
                explanation = self.explanation_service.explain_report(data)
                return {
                    "status": explanation["status"],
                    "message": "Report summary retrieved successfully.",
                    "data": data,
                    "explanation": explanation
                }

            if not test_name:
                return {
                    "status": "needs_clarification",
                    "message": "Which laboratory test are you asking about?"
                }

            data = self.report_service.get_result_with_reference(report_id, test_name)
            if intent in ("REFERENCE_RANGE", "RANGE_THRESHOLDS"):
                reference = data["reference_range"]
                lower = reference["lower_bound"]
                upper = reference["upper_bound"]
                unit = reference["unit"]
                if intent == "REFERENCE_RANGE":
                    message = (
                        f"The supplied reference range for {test_name} is "
                        f"{lower:g}-{upper:g} {unit}, including both limits."
                    )
                else:
                    message = (
                        f"For {test_name}, the lower threshold is {lower:g} {unit} "
                        f"and the upper threshold is {upper:g} {unit}. "
                        f"Values below {lower:g} are below range; values above "
                        f"{upper:g} are above range. Values equal to either "
                        "threshold are within range. These are the supplied "
                        "reference limits, not diagnostic cutoffs."
                    )
                return {
                    "status": "success",
                    "message": message + " These are synthetic coursework values.",
                    "data": data,
                }

            if intent == "TEST_DEFINITION":
                return {
                    "status": "success",
                    "message": data["description"],
                    "data": data
                }

            explanation = self.explanation_service.explain_test_result(data)
            return {
                "status": explanation["status"],
                "message": explanation["message"],
                "data": data,
                "explanation": explanation
            }
        except (DataServiceError, ValueError) as error:
            return self.safety_service.retrieval_error(error, report_id, test_name)

    # --------------------------------------------------
    # 9. View conversation history
    # --------------------------------------------------

    def get_history(self):

        return self.memory.get_history()

    # --------------------------------------------------
    # 10. View current conversation context
    # --------------------------------------------------

    def get_context(self):

        return self.memory.get_context()
