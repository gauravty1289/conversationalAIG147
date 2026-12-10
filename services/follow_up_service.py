"""Shared rule-based interpretation of short conversational follow-ups."""

import re


class FollowUpService:
    """Identify the requested task; entity resolution stays in the manager."""

    TEST_TASKS = {
        "TEST_VALUE", "TEST_DEFINITION", "REFERENCE_RANGE",
        "RANGE_THRESHOLDS", "RANGE_COMPARISON", "RESULT_EXPLANATION",
    }

    @classmethod
    def detect(cls, text, context, tests):
        text = re.sub(r"\s+", " ", text.lower().strip()).strip("?.! ")
        text = text.replace("what's", "what is").replace("it's", "it is")
        text = re.sub(r"^please ", "", text)
        if re.fullmatch(r"(?:repeat(?: that)?|say that again|show (?:it|that) again)", text):
            return (context or {}).get("last_intent") if (context or {}).get("last_intent") in cls.TEST_TASKS else "RESULT_EXPLANATION"
        if re.fullmatch(r"(?:(?:what (?:is|was|are)|show(?: me)?|tell me|give me) )?(?:(?:its|their|the|that|this|previous)(?: test(?:'s)?)? )?(?:value|result|level)s?", text):
            return "TEST_VALUE"
        if re.fullmatch(r"(?:(?:what (?:is|are)|show(?: me)?|tell me) )?(?:(?:its|the|that|this) )?(?:reference |normal )?range", text):
            return "REFERENCE_RANGE"
        if re.fullmatch(r"(?:is|was|are) (?:(?:it|that|this|the result|the value) )?(?:normal|high|low|within range|within the normal range|out of range)", text):
            return "RANGE_COMPARISON"
        if re.fullmatch(r"(?:what does (?:it|that|this|the result|the value) mean|explain(?: (?:it|that|this|more|further|the result))?|tell me more|can you elaborate|why(?: is (?:it|that|this)(?: high|low)?)?)", text):
            return "RESULT_EXPLANATION"
        if re.fullmatch(r"(?:(?:what (?:is|does)|show(?: me)?|tell me) )?(?:its |the )?(?:definition|description|meaning)", text):
            return "TEST_DEFINITION"
        # A new named test following 'and/what about' repeats the last test task.
        if tests and re.match(r"^(?:what about|how about|and)\b", text):
            last = (context or {}).get("last_intent")
            return last if last in cls.TEST_TASKS else "RESULT_EXPLANATION"
        return None
