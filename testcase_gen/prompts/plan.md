Your task: plan the UI test cases for one Jira story. Decide which UI test types apply, then outline every test case to write. No cap on the number of cases.

UI TEST TYPES (playbook 4.1, with "Applies when" rules and the out-of-scope list):
{{ui_types_doc}}

FIELD PATTERNS (playbook 4.2):
{{field_patterns}}

PAGE PATTERNS (playbook 4.3):
{{page_patterns}}

PRIORITY RULES (playbook 4.5):
{{priority_rules}}

Rules:
- `ui_types`: exactly these 13 types, each once, in this order: {{flagged_types}}. For each give `applies` (true/false) and `why` (one short sentence citing the AC, field or reason). "Covered by <case or story>" is an allowed reason when another story already covers it. Smoke and Accessibility always apply (or "Covered by ..."). Responsive and Cross-browser apply only when the sources list screen sizes or browsers; Visual / layout only when Figma is given or the sources describe position or look.
- `ac_conditions` (write this BEFORE the outline; it is the checklist the outline must cover): for every acceptance criterion, read it clause by clause together with the story description and list each condition that a tester must prove separately because it changes what the user sees. Look for: each mode, window, tab or view the AC names; each "included / not counted / except / only" rule (the inclusion and the exclusion are separate conditions); saved vs unsaved state when the text says which one counts; the empty / none / zero state and the user action that produces it; what changes, stays or refreshes after the action; each on-screen element, column, message or colour band the AC lists. Give each condition an id "<AC id>.<n>" (e.g. "AC1.1", "AC1.2") and one short sentence of text. Every AC has at least one condition.
- `usability_checklist`: 3-6 short checklist items (Usability is a checklist, never a case).
- `outline`: one item per test case to write. Each has a short `title` (what the case proves), `ui_types` (names from the list above), `covers` (AC ids it checks; may be empty only for pattern cases), `priority` (Critical, High, Medium, Low per the priority rules), `labels` (page label first: "{{page_label}}"; then test-type labels from {{type_labels}}; then status/run labels from {{run_labels}} only when a decision or assumption calls for them), and optional `notes` (assumption IDs, decision IDs, why a status label).
- Tagging each outline item (testers filter and trace cases by these tags, so tag what the case really checks):
  - `ui_types`: list EVERY type the case exercises, not only the main one. If the expected result is an on-screen state or message (an empty state, a placeholder such as "Unknown" or "—", a badge or count, a faded, disabled or highlighted element, a dialog, an error or success message), also tag "UI states and messages". If the case checks one example from each group of values that the page treats differently (for example colour bands, status groups, value ranges or categories), also tag "Equivalence partitioning", also when the values are displayed rather than typed.
  - `covers`: list EVERY acceptance criterion whose behaviour the case checks, also for Smoke, Accessibility, Responsive, Visual and other pattern cases (list the ACs of the elements the case uses). Leave `covers` empty only when the case checks no acceptance criterion at all.
- `conditions` on each outline item: the condition ids from `ac_conditions` that the case proves. Every condition must be proved by at least one outline item; give a condition its own item when its setup or expected result differs from the other conditions of the item. Pattern cases (Smoke, Accessibility, Responsive, field patterns) may list no conditions.
- Every acceptance criterion must be covered by at least one outline item. Add field-pattern and page-pattern cases for the fields and page in the page model. Every type marked applies needs at least one outline item tagged with it.
- Never plan out-of-scope types (security, API/backend, performance/load, regression/sanity, data-driven, exploratory, UAT).
- Follow the team decisions: they can remove cases (e.g. "no SSO cases"), set labels (known-defect, needs-confirmation, blocked, not-repeatable, run-last) or fix expected results.

Example of a `ui_types` list from another story (shape only):
{{example}}

Output JSON: {"ui_types": [{"type", "applies", "why"}], "ac_conditions": [{"ac", "conditions": [{"id", "text"}]}], "usability_checklist": [...], "outline": [{"title", "ui_types", "covers", "conditions", "priority", "labels", "notes"}]}
---user---
STORY ({{story_key}}):
{{story}}

PAGE MODEL:
{{page_model}}

ASSUMPTIONS:
{{assumptions}}

OPEN QUESTIONS (unanswered; affected cases keep the intended result and carry the default label):
{{questions}}

TEAM DECISIONS:
{{decisions}}
