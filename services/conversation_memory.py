"""Small, in-process conversation memory for the rule-based assignment.

Create one memory per conversation. Nothing is written to disk; reset or a
Python/kernel restart clears it. This is context storage, not an LLM.
"""

from copy import deepcopy
from datetime import datetime


class ConversationMemory:
    """Keep active entities, completed turns, and an unfinished request."""

    def __init__(self):
        self.context = {}
        self.history = []
        self.pending_request = None
        self.reset()

    def reset(self):
        """Clear all session state while preserving container references."""
        self.context.clear()
        self.context.update({
            "current_report_id": None,
            "current_test": None,
            "last_intent": None,
            "last_response": None,
        })
        self.history.clear()
        self.pending_request = None

    def remember_turn(self, user_message, response):
        """Store an independent snapshot so caller edits cannot change memory."""
        self.context["last_response"] = deepcopy(response)
        self.history.append({
            "timestamp": datetime.now().isoformat(),
            "user_message": user_message,
            "intent": response.get("intent"),
            "report_id": response.get("report_id"),
            "test_name": response.get("test_name"),
            "status": response.get("status"),
            "response": response.get("message"),
        })

    def get_context(self):
        """Return a snapshot of active conversation context."""
        return deepcopy(self.context)

    def get_history(self):
        """Return snapshots of completed conversation turns."""
        return deepcopy(self.history)
