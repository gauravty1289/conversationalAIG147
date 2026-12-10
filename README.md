# Group 147 ? Laboratory Report Explainer

A conversational AI assignment that explains **synthetic laboratory reports**.
Users select a report, ask about a test, and continue with short follow-up
questions. The same Python services support a terminal interface, a notebook,
and a simple Streamlit chat.

This project uses **rule-based NLP, not an LLM**. It needs no AI API key, model
training, or external AI service. All patient records, results, and reference
ranges are fictional coursework examples and must not be used for clinical decisions.

## How we built it

We divided the application into small services with separate responsibilities:

1. Store laboratory reports and reference ranges in two JSON files.
2. Recognize report IDs, test names, and user intents using regular expressions
   and a catalog of test aliases.
3. Handle close spelling mistakes using Python's `difflib` string matching.
4. Remember the active report, test, and previous task for follow-up questions.
5. Retrieve the requested record and its linked reference range from JSON.
6. Compare the value with the supplied limits and build a template-based explanation.
7. Apply safety rules for diagnosis, medicine, missing data, and ambiguity.
8. Expose the conversation through terminal input, notebook cells, or Streamlit.

The main tools are Python, JSON, `re`, `difflib`, `unittest`, and Streamlit.
The service layer uses the Python standard library; Streamlit is the web UI dependency.

## Project structure

```text
conversationalAIG147/
|-- README.md
|-- requirements.txt
|-- chat.py
|-- streamlit_app.py
|-- conversation_manager_main.ipynb
|-- data/
|   |-- lab_reports.json
|   `-- reference_ranges.json
|-- services/
|   |-- conversation_manager.py
|   |-- conversation_memory.py
|   |-- intent_service.py
|   |-- follow_up_service.py
|   |-- report_service.py
|   |-- explanation_service.py
|   `-- safety_service.py
`-- tests/
    |-- test_conversation_memory.py
    |-- test_datasets.py
    |-- test_generic_followups.py
    |-- test_intent_servoice.py
    |-- test_name_service.py
    |-- test_range_questions.py
    |-- test_safety_service.py
    |-- test_test_name_service.py
    `-- test_value_questions.py
```

Generated `__pycache__/` folders contain Python bytecode and are not source files.

### Current layout issues

The tree above reflects the files currently on disk. Two import issues must be
resolved before the app and full test suite can run:

- `tests/test_name_service.py` contains the **application's `TestNameService` class**,
  not unit tests. Its intended location is `services/test_name_service.py`, which
  is the path imported by the conversation manager and spelling tests. Move it
  back to that location.
- `tests/test_intent_servoice.py` is a print-based intent demonstration. Its import
  should be `from services.intent_service import IntentDetectionService`, rather
  than `from intent_service import IntentDetectionService`. The filename also
  contains a spelling mistake, but the import is what prevents execution.

These issues were found while checking this documentation. The commands below
assume the imports have been corrected. No application files were changed as
part of this README update.

## What each application file does

| File | Responsibility |
| --- | --- |
| `chat.py` | Builds the manager, formats responses, and runs the terminal chat loop. Also exposes `run_chat()` for notebook use. |
| `streamlit_app.py` | Displays chat messages, prompts for a report ID, keeps the manager in each browser session, and provides a reset button. |
| `conversation_manager_main.ipynb` | Demonstrates service initialization, a multi-turn conversation, context/history inspection, memory, and reset. |
| `requirements.txt` | Declares the Streamlit dependency for the browser interface. |
| `data/lab_reports.json` | Stores fictional patient/report metadata and measured test results. |
| `data/reference_ranges.json` | Stores reference IDs, limits, units, test descriptions, and synthetic source information. |

### Services

| File | Responsibility |
| --- | --- |
| `services/conversation_manager.py` | Coordinates safety, intent detection, spelling resolution, context, retrieval, responses, and history. Main entry point: `handle_message()`. |
| `services/conversation_memory.py` | Stores the current report/test, last intent/response, turn history, and pending clarification. Provides reset and independent context/history snapshots. |
| `services/intent_service.py` | Extracts IDs such as `LAB1001`, recognizes test aliases, and classifies requests such as values, definitions, ranges, thresholds, summaries, and report changes. |
| `services/follow_up_service.py` | Interprets short follow-ups and carries the previous task to a newly named test, such as `and haemoglobin?`. |
| `services/report_service.py` | Loads and validates JSON, retrieves tests and ranges, checks units, computes range status, and raises specific missing-data errors. |
| `services/explanation_service.py` | Builds readable test explanations, classifications, report summaries, and disclaimers from retrieved records. |
| `services/safety_service.py` | Declines diagnosis/prescription requests, handles corrections, asks about ambiguous tests, explains scope, and translates missing-data errors. |
| `tests/test_name_service.py` ? intended as `services/test_name_service.py` | Matches test names and suggests confident spelling corrections. Unknown or ambiguous names must not silently reuse the previous test. |

### Test and demonstration files

| File under `tests/` | What it checks |
| --- | --- |
| `test_conversation_memory.py` | Report/test memory, pending clarification, reset, session separation, and context snapshots. Also supplies the manager helper used by other tests. |
| `test_datasets.py` | Unique IDs, matching test/range links, units, flags, boundaries, and recognition of new tests. |
| `test_generic_followups.py` | Follow-up tasks across multiple tests, switching subjects, and missing-context behavior. |
| `test_range_questions.py` | Distinguishes definitions, reference ranges, thresholds, and result comparisons. |
| `test_safety_service.py` | Refusals, missing tests/ranges, ambiguous names, scope, and corrections. |
| `test_test_name_service.py` | Spelling suggestions, uncertain matches, and prevention of stale-test answers. |
| `test_value_questions.py` | Short value requests, selected-report values, and contextual value follow-ups. |
| `test_intent_servoice.py` | Prints intent-detection examples; it is a manual demonstration, not an assertion-based unit test. |
| `test_name_service.py` | Misplaced application service; see the layout note above. |

## How a message is processed

```text
Terminal / Notebook / Streamlit
              |
              v
     ConversationManager
              |
              +--> Safety checks and correction parsing
              +--> Test-name matching / spelling suggestions
              +--> Intent and follow-up interpretation
              +--> Resolve report and test from session memory
              +--> Retrieve JSON result and reference range
              +--> Build the requested explanation or summary
              +--> Save response and conversation history
              |
              v
       Display the answer
```

For example, after selecting `LAB1001`:

| User message | Interpretation |
| --- | --- |
| `What is TSH?` | Retrieve the description and remember TSH as the current test. |
| `its value` | Retrieve TSH's measured value from the selected report. |
| `its range` | Show TSH's supplied reference interval. |
| `what are its thresholds?` | Explain the lower and upper reference limits. |
| `is it normal?` | Compare the measured value with the supplied limits. |
| `and haemoglobin?` | Repeat the preceding task for Haemoglobin and update the current test. |
| `himoglobin range` | Suggest Haemoglobin and show its range when the spelling match is confident. |
| `Actually creatinine` | Change the selected test and retrieve fresh data. |

An unknown explicit test name asks for clarification instead of answering about
the previous test. These are phrase-based rules, so not every possible wording
is understood.

## Setup and running

Use a recent Python version supporting `str | None` annotations (Python 3.10+).
Run commands from the project root. Resolve the layout issues above first.

### Streamlit interface

```powershell
python -m pip install -r requirements.txt
python -m streamlit run streamlit_app.py
```

Open the local URL printed in the terminal. The app asks for a report ID and
shows `LAB1001` as an example. It validates the ID before accepting questions.
The sidebar shows the active report/test and a **Reset conversation** button.
Typing `/reset` also clears the session and returns to the report-ID prompt.

### Terminal interface

```powershell
python chat.py
```

Enter `LAB1001`, then a question such as `What is my TSH value?`.
The terminal interface does not require Streamlit.

| Command | Action |
| --- | --- |
| `/help` | Show examples and available commands. |
| `/context` | Show the active report, test, and last intent. |
| `/history` | Show the current session's conversation. |
| `/reset` | Clear memory and ask for a report ID again. |
| `/exit`, `exit`, `quit` | End the chat. Ctrl+C also exits. |

### Notebook interface

Open `conversation_manager_main.ipynb` in a Jupyter-compatible environment and
run cells from the top. The notebook demonstrates the services directly; its
final reset cell intentionally clears memory.

For interactive input in a notebook cell:

```python
from chat import run_chat
run_chat()
```

Use `run_chat(conversation)` to reuse an existing notebook manager and its memory.
A Jupyter environment is needed to run notebook cells; it is not included in
`requirements.txt`.

## Data structure and available reports

The JSON dataset is version 1.1, with **six reports, 17 distinct tests,
18 reference-range entries, and 92 results**. Haemoglobin has separate synthetic
male/female range entries.

| Report | Dataset example |
| --- | --- |
| `LAB1001`, `LAB1002` | Full panels with a mixture of result classifications. |
| `LAB1003` | All 17 results within their supplied reference ranges. |
| `LAB1004` | Results exactly on lower or upper boundaries. |
| `LAB1005` | Alternating below-range and above-range results. |
| `LAB1006` | Seven CBC/electrolyte results; other tests are intentionally absent. |

Tests: Haemoglobin, White Blood Cell Count, Platelet Count, TSH, Fasting Glucose,
HbA1c, Creatinine, Urea, Sodium, Potassium, Calcium, ALT, AST, Total Bilirubin,
Albumin, Mean Corpuscular Volume, and Free T4.

`lab_reports.json` contains a top-level `reports` list. Each report contains
metadata and a `tests` list. A test stores its `test_id`, `test_name`, `value`,
`unit`, `reference_range_id`, and `reported_flag`.

`reference_ranges.json` contains a `reference_ranges` list. Each entry stores
its ID, test identity, population, numeric lower/upper bounds, unit, description,
and synthetic source citation. The result's `reference_range_id` links the two
files. The report service calculates classification from the numeric bounds;
it retains the supplied flag separately.

Boundaries are inclusive: a value equal to either limit is within range.
Reference limits are not diagnostic cutoffs. All values and source labels are
illustrative coursework fixtures, not validated medical guidance.

To extend the dataset, add a range entry, link a report test to its ID, keep units
consistent, and add the test's canonical name/aliases to `IntentDetectionService`.
Restart the app after changing code or JSON: resetting a conversation clears
memory but does not reload already-loaded datasets.

## Memory and safety

Memory is temporary and belongs to one manager instance. Streamlit keeps a
separate manager per browser session. Recreating the manager, resetting it, or
restarting the process clears conversation context; there is no persistent
conversation database.

| Situation | Behavior |
| --- | --- |
| Diagnosis request | Politely declines to diagnose. |
| Medicine or dose request | Does not prescribe or recommend doses. |
| Missing test | Explains that the test is unavailable in the selected report. |
| Missing reference range | Does not invent a range or generate a comparison. |
| Ambiguous test | Asks which test the user means. |
| Unrelated question | Explains the laboratory-report assistant's scope. |
| Correction | Updates the selected report/test and retrieves again. |

A successful report switch clears the previous test. A failed report/test
request preserves the previous working context. Corrections select existing
records; they do not edit measured laboratory values in JSON.

## Running checks

After resolving the two import issues documented above:

```powershell
python -m unittest discover -s tests -v
```

Use `-s tests` because the test files are now under that directory. The intent
demonstration prints examples; the other test modules contain assertions.
At the time of this README update, discovery fails on the documented missing
service import and outdated demo import, so the current checkout must not be
reported as passing until those are corrected.

## Assignment limitations

- Rule-based NLP and template responses; no LLM or unrestricted language understanding.
- Local synthetic JSON records; no real laboratory integration or patient authentication.
- No diagnosis, treatment recommendations, or prescription generation.
- No persistent chat storage or training from conversation history.
- Fuzzy matching helps with close spellings but asks for clarification when uncertain.
- Multi-test requests ask the user to select a test before answering.
