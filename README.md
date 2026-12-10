# Synthetic Lab Report Explainer (Phase I + Phase II foundation)

A runnable, standard-library Python conversational assistant. All patients, reference ranges, and reports are **synthetic**. It is not a medical device and provides no diagnosis.

## Run
`python app.py`

## Example
- `P001 hemoglobin=11 g/dL glucose=90 mg/dL`
- `make hemoglobin=13 g/dL instead`
- `save`
- `confirm`
- `show R-XXXXXXXX` (use the actual ID returned)

## Supported workflow
- Multi-slot extraction from free text; updates across turns; reset and cancel.
- Patient lookup in mock JSON store; range lookup and per-result source citations.
- Validation of patient IDs, values and units; correction invalidates pending confirmation.
- Save requires explicit confirmation, writes to mock JSON back end, returns a verifiable ID.
- Handles missing patients/reports, multiple IDs, unit errors, simulated service failures and out-of-scope diagnostic requests.
- `data.json` is the mock service and supplied synthetic guide; set `service_error` to `true` to test failures.

## Phase II extension in same GitHub repository
Keep this code and add a web UI, tests, conversation persistence, audit logging, structured range-guide ingestion and more nuanced ambiguity handling. This deliverable is a local foundation, not a claim that a GitHub repository was modified.

## Limitations
Only three named tests and two synthetic patients are supported. Input format for results is `test=value unit`. Reference ranges are illustrative, not clinical standards. Records are local and not suitable for real patient data.

## Conversation manager memory (notebook)

`conversation_manager_main.ipynb` uses `services/conversation_manager.py` and
`services/conversation_memory.py`. This is a separate rule-based workflow from
`app.py`; it requires no LLM, API key, database, or additional packages.

Each manager automatically owns session memory containing the active report,
current test, last intent/response, turn history, and a pending clarification.
For example:

```python
conversation.handle_message("What is my TSH value?")  # asks for a report ID
conversation.handle_message("LAB1001")               # answers the original value question
conversation.handle_message("What does that mean?")  # remembers TSH and LAB1001
conversation.handle_message("Is it normal?")         # compares the same result
print(conversation.get_context())
print(conversation.get_history())
conversation.reset_conversation()                    # clears all memory
```

A new explicit question replaces a pending clarification. A successful switch
to another report clears the previous test; a failed request preserves the
previous active report and test. Context/history getters return independent
snapshots. Each manager has separate memory unless the same `ConversationMemory`
instance is deliberately passed as its optional `memory` argument.

Memory lasts only while that instance exists. Recreating the manager, restarting
the notebook kernel, or resetting clears it. It does not provide unrestricted
language understanding or recall across restarts. Run the notebook from the top
to load changed services; the final reset cell deliberately clears the example
conversation.

Run checks with `python -m unittest discover -v`.

## Safety and validation

`services/safety_service.py` centralizes the notebook manager's deterministic
safety rules. `ConversationManager` creates it automatically; callers may inject
one with the optional `safety_service` argument.

| Situation | Behaviour |
| --- | --- |
| Diagnosis request | Politely declines and directs the user to a qualified professional. |
| Medicine or dose request | Does not prescribe or suggest a dose. |
| Test missing from report | Returns `unavailable` and explains that the report has no such test. |
| Reference range missing | Returns `incomplete_data`; does not generate a comparison or range. |
| Several possible tests or a vague test name | Returns `needs_clarification` and asks for a specific test. |
| Unrelated question | Explains the laboratory-report assistant's scope. |
| Explicit correction | Updates the selected report/test and retrieves again. |

Correction examples after asking about TSH in LAB1001:
`Actually haemoglobin`, `Not haemoglobin, TSH instead`, and `I meant LAB1002`.
Corrections select existing dataset records; they do not overwrite measured lab
values. An unavailable corrected test or invalid report preserves the previous
working context. For a request naming several tests, the assistant asks the user
to choose one before retrieval. Respond with its test name to continue.

These are assignment-level phrase rules, with tests in `test_safety_service.py`;
they do not understand every possible wording. The separate `app.py` workflow
is unchanged.

## Interactive conversation manager

Run `python chat.py` from the project folder for a plain text chat using the
conversation manager, session memory, and safety service. No extra packages are
needed. The chat first asks for a report ID and shows `LAB1001` as an example.
After a valid ID is selected, ask `What is my TSH value?`, then
`What does that mean?` or `Is it normal?`. Invalid IDs are rejected; `/reset`
asks for a report ID again.

Commands: `/help`, `/context`, `/history`, `/reset`, and `/exit`.
Ctrl+C also exits. Memory is kept only for the current session.

To interact from a notebook cell:

```python
from chat import run_chat
run_chat()
```

To continue with the notebook's existing conversation and its memory instead,
use `run_chat(conversation)`. Report summaries display each test explanation.

## Streamlit chat

```powershell
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

Open the local URL shown in the terminal. Enter `LAB1001` first; the app validates
it before accepting questions. Then ask `What is my TSH value?`, follow up with
`Is it normal?`, or try `Actually haemoglobin`. Each browser session keeps its
own manager, chat history, and safety checks. Use **Reset conversation** in the
sidebar or type `/reset` to start again with the report-ID prompt.
No LLM or API key is required. This UI uses the existing services, not
`app_mikin.py`. Session state is temporary, not persistent storage.

## Expanded synthetic JSON dataset

The notebook, terminal chat, and Streamlit app use `data/lab_reports.json` and
`data/reference_ranges.json` (version 1.1). These contain 18 illustrative range
entries for 17 tests and six fictional reports with 92 results. Original results
in LAB1001 and LAB1002 are preserved and extended.

| Reports | Examples |
| --- | --- |
| LAB1001, LAB1002 | Original patients with additional tests and mixed flags |
| LAB1003 | All 17 tests within the supplied synthetic ranges |
| LAB1004 | All 17 tests exactly at inclusive range boundaries |
| LAB1005 | Alternating below-range and above-range examples |
| LAB1006 | Seven CBC/electrolyte tests; other tests are intentionally absent |

Added tests: HbA1c, Creatinine, Urea, Sodium, Potassium, Calcium, ALT, AST,
Total Bilirubin, Albumin, Mean Corpuscular Volume (MCV), and Free T4.
Try `What is my creatinine value?` after selecting LAB1003, or ask for a report
summary. Restart the running chat or Streamlit server to reload changed JSON data if
an existing manager was created before the update.

All added values and ranges are illustrative coursework fixtures, not validated
clinical intervals. Each result links to a matching range and unit. The separate
`data.json` used by the legacy assistant has not been changed.

## Test-name spelling suggestions

`services/test_name_service.py` uses the configured test catalog and Python's
standard-library string matching. For a confident spelling match, such as
`himoglobin range`, the manager asks `Are you asking about Haemoglobin?` and
shows the requested details from the selected report. It works with other test
names too, rather than a hardcoded list of spelling mistakes.

Weak or ambiguous matches ask for clarification without retrieving the previous
test. Pronoun follow-ups such as `Is it normal?` still reuse the current test.
Short abbreviations require an exact match to avoid guessing. Restart the
running app after code changes.

## Generic follow-ups

`services/follow_up_service.py` interprets common short follow-ups for any
recognized current test: `its value`, `show its range`, `what are its thresholds?`,
`is that high?`, `what does it mean?`, `explain it`, `tell me more`,
`its definition`, and `repeat that`. After `TSH range`, `and haemoglobin?`
requests the same task for Haemoglobin; subsequent pronouns refer to Haemoglobin.
Missing context asks for clarification, and unknown explicit names are not
silently replaced with the previous test. Safety refusals retain priority.
This remains a phrase-based assignment implementation, not unrestricted natural
language understanding. Regression coverage includes multiple test names and
reset/no-context cases in `test_generic_followups.py`.
