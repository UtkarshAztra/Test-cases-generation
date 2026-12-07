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
- `usability_checklist`: 3-6 short checklist items (Usability is a checklist, never a case).
- `outline`: one item per test case to write. Each has a short `title` (what the case proves), `ui_types` (names from the list above), `covers` (AC ids it checks; may be empty only for pattern cases), `priority` (Critical, High, Medium, Low per the priority rules), `labels` (page label first: "{{page_label}}"; then test-type labels from {{type_labels}}; then status/run labels from {{run_labels}} only when a decision or assumption calls for them), and optional `notes` (assumption IDs, decision IDs, why a status label).
- Every acceptance criterion must be covered by at least one outline item. Add field-pattern and page-pattern cases for the fields and page in the page model. Every type marked applies needs at least one outline item tagged with it.
- Never plan out-of-scope types (security, API/backend, performance/load, regression/sanity, data-driven, exploratory, UAT).
- Follow the team decisions: they can remove cases (e.g. "no SSO cases"), set labels (known-defect, needs-confirmation, blocked, not-repeatable, run-last) or fix expected results.

Example of a `ui_types` list from another story (shape only):
{{example}}

Output JSON: {"ui_types": [{"type", "applies", "why"}], "usability_checklist": [...], "outline": [{"title", "ui_types", "covers", "priority", "labels", "notes"}]}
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
