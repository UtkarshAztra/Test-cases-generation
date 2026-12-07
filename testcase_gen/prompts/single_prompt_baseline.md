Baseline (experiment E1): write every UI test case for the story below in one go, using only the page documentation and the playbook. No intermediate steps.

PLAYBOOK:
{{playbook}}

Output JSON: {"test_cases": [{"outline_key", "summary", "description_parts": {"goal", "preconditions", "assumptions", "notes"}, "priority", "labels", "category", "covers", "ui_test_types", "steps": [{"step_no", "step_description", "input_data", "expected_outcome"}], "saves_data", "irreversible", "wrong_signins", "known_defect_expect", "extra_minutes"}]}
---user---
STORY:
{{story}}

PAGE DOC:
{{page_doc}}

TEAM DECISIONS:
{{decisions}}
