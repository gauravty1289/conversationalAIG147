"""Plain terminal/notebook interface for the rule-based lab report assistant.

Run: python chat.py
Notebook: from chat import run_chat; run_chat()
"""

import re

from services.conversation_manager import ConversationManager
from services.explanation_service import ExplanationService
from services.intent_service import IntentDetectionService
from services.report_service import DataServiceError, LabReportService


REPORT_PROMPT = "Please enter your lab report ID first. For example, type LAB1001 and press Enter."


HELP = """Start by entering a report ID, for example: LAB1001.
Then ask about the selected laboratory report, for example:
  What is my TSH value in LAB1001?
  What does that mean?
  Is it normal?
  Actually haemoglobin
  Show my report summary

Commands:
  /help     Show examples and commands
  /context  Show the remembered report and test
  /history  Show this session's conversation
  /reset    Clear this session's memory
  /exit     Exit (quit and exit also work)
"""


def create_conversation():
    """Construct the existing manager with memory and safety enabled."""
    return ConversationManager(
        intent_service=IntentDetectionService(),
        report_service=LabReportService(),
        explanation_service=ExplanationService(),
    )


def format_response(response):
    """Render a response, including individual results for report summaries."""
    lines = [response.get("message") or "No response is available."]
    explanation = response.get("explanation") or {}
    if "explanations" in explanation:
        summary = explanation.get("summary", {})
        lines.append(
            "Tests: {total_tests} | Within range: {within_range} | "
            "Above range: {above_range} | Below range: {below_range}".format(
                total_tests=summary.get("total_tests", 0),
                within_range=summary.get("within_range", 0),
                above_range=summary.get("above_range", 0),
                below_range=summary.get("below_range", 0),
            )
        )
        for item in explanation["explanations"]:
            lines.append("- " + item.get("message", "Result unavailable."))
    disclaimer = explanation.get("disclaimer")
    if disclaimer:
        lines.append(disclaimer)
    return "\n".join(lines)


def run_chat(conversation=None):
    """Interact until exit, EOF, or Ctrl+C; reuse a manager if supplied.

    The session is kept in memory only. This function also works in a notebook
    cell with Python's standard input prompt and needs no UI packages.
    """
    if conversation is None:
        try:
            conversation = create_conversation()
        except (OSError, DataServiceError, ValueError) as error:
            print(f"Could not start the assistant: {error}")
            return

    print("Lab Report Assistant (synthetic assignment data)")
    print("I explain supplied reports and ranges; I cannot diagnose or prescribe.")
    print("Memory lasts for this session. Type /help for examples.\n")
    if not conversation.get_context()["current_report_id"]:
        print("Assistant:", REPORT_PROMPT)
    while True:
        try:
            needs_report = not conversation.get_context()["current_report_id"]
            message = input("Lab report ID: " if needs_report else "You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        command = message.lower()
        if command in ("/exit", "exit", "quit"):
            print("Goodbye.")
            break
        if not message:
            if needs_report:
                print("Assistant:", REPORT_PROMPT)
            continue
        if command == "/help":
            print(HELP)
        elif command == "/reset":
            print("Assistant:", conversation.reset_conversation()["message"])
            print("Assistant:", REPORT_PROMPT)
        elif command == "/context":
            context = conversation.get_context()
            print("Report:", context["current_report_id"] or "Not selected")
            print("Test:", context["current_test"] or "Not selected")
            print("Last intent:", context["last_intent"] or "None")
        elif command == "/history":
            history = conversation.get_history()
            if not history:
                print("No messages yet.")
            for turn in history:
                print("You:", turn["user_message"])
                print("Assistant:", turn["response"])
        elif command.startswith("/"):
            print("Unknown command. Type /help to see available commands.")
        elif needs_report:
            # Require a single report ID before beginning the question loop.
            if not re.fullmatch(r"LAB[-_ ]?\d+", message, re.IGNORECASE):
                print("Assistant:", REPORT_PROMPT)
            else:
                result = conversation.handle_message("Use report " + message)
                print("Assistant:", format_response(result))
                if result["status"] == "success":
                    print("You can now ask a question. For example: What is my TSH value?")
                else:
                    print("Assistant:", REPORT_PROMPT)
        else:
            print("Assistant:", format_response(conversation.handle_message(message)))
        print()


if __name__ == "__main__":
    run_chat()
