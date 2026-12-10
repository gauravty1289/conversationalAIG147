
from intent_service import IntentDetectionService

engine = IntentDetectionService()

questions = [
    "What is TSH?",
    "What is my TSH value?",
    "Is my TSH normal?",
    "Why is my TSH high?",
    "Explain my entire report",
    "Explain my TSH and haemoglobin",
    "Do I have thyroid disease?",
    "Use report LAB1002",
    "Tell me about my glucose"
]

for question in questions:

    result = engine.process(question)

    print("\nUser:", question)
    print("Intent:", result["intent"])
    print("Tests:", result["test_names"])
    print("Report:", result["report_id"])
    print("Clarification:", result["requires_clarification"])


test_queries = [
    "Explain my TSH result",
    "Is my TSH within the normal range?",
    "What is my haemoglobin value?",
    "Show my report summary",
    "What is my TSH value in LAB1001?",
    "Can you diagnose me?",
    "Should I take medicine for TSH?",
    "What about haemoglobin?"
]

for query in test_queries:
    result = engine.process(query)

    print("\nUser:", query)
    print("Intent:", result["intent"])
    print("Tests:", result["test_names"])
    print("Report:", result["report_id"])
