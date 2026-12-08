Your task: write complete UI test cases for the outline items given, in QMetry fields. A tester who has never seen the app must be able to run each case from the text alone.

QUALITY RULES (playbook 4.4):
{{quality_rules}}

PRIORITY RULES (playbook 4.5):
{{priority_rules}}

{{shared_steps}}

Case rules:
- One case per outline item, in the same order. Copy the item's `key` into `outline_key`, and use its `ui_types` (as `ui_test_types`), `covers`, `priority` and `labels` unless a rule below forces a change. When the item has `checks`, the case must set up and prove each of them: the steps create that condition on the page and the expected outcomes show its result.
- `description_parts`: `goal` (one sentence: what the case proves), `preconditions` (state, account, data; use the shared preconditions), `assumptions` (list of strings, each starting with the assumption ID it relies on, e.g. "SP A4: no maximum for Override"; empty list if none), `notes` (string or null).
- Status/run labels and the exact note text the description must contain (put the note text in `notes` or `preconditions`):
{{run_labels}}
  - known-defect: also set `known_defect_expect` to the exact wrong text the page shows today (e.g. "Login failed"); the expected outcome states the intended behaviour.
  - blocked: the preconditions say "This case can run only when ..." (the missing data).
  - not-repeatable: any case that clicks Approve; precondition "Fresh recommendation data ...".
  - run-last: notes contain "RUN LAST".
- Steps: numbered from 1, short, using the exact on-screen names from the page model and name map. `input_data` holds the exact value typed (or "" when none). `expected_outcome` is clearly pass/fail and names the exact message or state, copied word for word from the page model. Never use these words: works, correctly, properly, as expected, appropriate, should work.
- Credentials: only the placeholders TEST_USER and TEST_PASSWORD. Never a real email or password. Invalid emails use the example.com domain.
- `saves_data`: true if the case saves data. Every saving case ends with cleanup steps (see CLEANUP). `irreversible`: true if it stores something the cleanup cannot undo (e.g. a Reason text). `wrong_signins`: how many failed sign-in attempts the case makes (0 if none). `extra_minutes`: extra waiting minutes beyond 1 per step (usually 0).
- `category`: one of {{categories}}. Use the page label first in `labels`; only labels from: {{all_labels}}.
- Cases are independent and repeatable. Team decisions override assumptions and the page doc.

Examples of previous cases (style only: naming, step detail, priority — not content):
{{examples}}

Output JSON: {"test_cases": [{"outline_key", "summary", "description_parts": {"goal", "preconditions", "assumptions", "notes"}, "priority", "labels", "category", "covers", "ui_test_types", "steps": [{"step_no", "step_description", "input_data", "expected_outcome"}], "saves_data", "irreversible", "wrong_signins", "known_defect_expect", "extra_minutes"}]}
---user---
STORY ({{story_key}}):
{{story}}

PAGE MODEL:
{{page_model}}

NAME MAP AND ASSUMPTIONS:
{{ui_map}}

TEST DATA:
{{test_data}}

TEAM DECISIONS:
{{decisions}}

OUTLINE ITEMS TO WRITE ({{n_items}}):
{{outline}}
