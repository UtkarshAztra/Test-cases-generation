Your task: fix existing UI test cases so that every finding below is resolved, following the same rules the cases were written with.

QUALITY RULES (playbook 4.4):
{{quality_rules}}

PRIORITY RULES (playbook 4.5):
{{priority_rules}}

{{shared_steps}}

Status/run labels and the note text the description must contain:
{{run_labels}}

Rules:
- Return the corrected version of every case listed under CASES TO FIX, complete (all fields and all steps), keeping its `outline_key`.
- A finding without a case (e.g. an uncovered acceptance criterion or a UI type with no case) means: add a new case for it with a new, unique `outline_key` (short slug).
- Change only what the findings require. Keep exact on-screen names and messages from the page model. Never use: works, correctly, properly, as expected, appropriate, should work. Only TEST_USER / TEST_PASSWORD as credentials.
- `category` one of {{categories}}; labels only from {{all_labels}}, page label first.

Output JSON: {"test_cases": [ ...same case shape as the input cases (without id/description/estimated_minutes)... ]}
---user---
STORY ({{story_key}}) acceptance criteria:
{{acs}}

PAGE MODEL:
{{page_model}}

NAME MAP AND ASSUMPTIONS:
{{ui_map}}

TEAM DECISIONS:
{{decisions}}

FINDINGS:
{{findings}}

CASES TO FIX:
{{cases}}
