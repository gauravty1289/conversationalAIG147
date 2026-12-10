"""Simple Streamlit interface for the rule-based assignment assistant.

Install: python -m pip install -r requirements.txt
Run:     python -m streamlit run streamlit_app.py
"""

import re

import streamlit as st

from chat import create_conversation, format_response
from services.report_service import DataServiceError


WELCOME = "Please enter your lab report ID first. For example, type LAB1001."


def reset_chat():
    """Clear only this browser session's conversation."""
    st.session_state.conversation.reset_conversation()
    st.session_state.messages = [{"role": "assistant", "content": WELCOME}]


def main():
    st.set_page_config(page_title="Lab Report Assistant", page_icon="??")
    st.title("Lab Report Assistant")
    st.caption("Synthetic assignment data. Rule-based explanations; no LLM or API key needed.")

    # Store a separate manager for every user session, never in a global cache.
    if "conversation" not in st.session_state:
        try:
            st.session_state.conversation = create_conversation()
        except (OSError, DataServiceError, ValueError) as error:
            st.error(f"Could not load the report data: {error}")
            st.stop()
    if "messages" not in st.session_state:
        st.session_state.messages = [{"role": "assistant", "content": WELCOME}]

    conversation = st.session_state.conversation
    with st.sidebar:
        st.button("Reset conversation", on_click=reset_chat)
        context = conversation.get_context()
        st.write("Report:", context["current_report_id"] or "Not selected")
        st.write("Test:", context["current_test"] or "Not selected")
        st.caption("Memory is held in this browser session and cleared by reset. It is not saved to disk.")
        st.write("Example questions after selecting a report:")
        st.code("What is my TSH value?\nWhat does that mean?\nIs it normal?\nActually haemoglobin\nShow my report summary", language=None)

    st.info("I can explain report values and supplied ranges. I cannot diagnose conditions or prescribe medicines.")
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.text(message["content"])

    needs_report = not conversation.get_context()["current_report_id"]
    prompt = st.chat_input("Enter your report ID, e.g. LAB1001" if needs_report else "Ask about your laboratory report")
    if prompt and prompt.strip():
        prompt = prompt.strip()
        if prompt.lower() == "/reset":
            reset_chat()
            st.rerun()

        st.session_state.messages.append({"role": "user", "content": prompt})
        if needs_report:
            if not re.fullmatch(r"LAB[-_ ]?\d+", prompt, re.IGNORECASE):
                answer = WELCOME
            else:
                result = conversation.handle_message("Use report " + prompt)
                answer = format_response(result)
                if result["status"] == "success":
                    answer += "\nYou can now ask a question. For example: What is my TSH value?"
                else:
                    answer += "\n" + WELCOME
        else:
            answer = format_response(conversation.handle_message(prompt))
        st.session_state.messages.append({"role": "assistant", "content": answer})
        # Redraw history and sidebar from the updated session context.
        st.rerun()


if __name__ == "__main__":
    main()
