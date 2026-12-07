Your task: fix the on-screen names a tester will use for this story, list every assumption the test cases will rest on, and raise questions for the team where an expected result depends on something that is not decided.

Rules:
- `names`: map each concept the story talks about to its exact on-screen name from the page model (e.g. "sign-in button" -> "Sign in"). Only names that appear in the page model or page doc.
- `assumptions`: every guess, and every page-doc assumption this story relies on. Keep the page-doc assumption IDs exactly as given (e.g. "{{prefix}} A1"). New assumptions get the next free number with the same prefix ("{{prefix}} A<n>"). `source` says where it comes from ("page.md#Assumptions", "story OQ2", "page model warning", ...).
- Team decisions override assumptions: if a decision settles a point, do not list it as an open assumption and do not raise a question about it.
- `questions`: raise one only when an expected result depends on something undecided (story open questions not settled by a decision, page-model warnings, contradictions between sources). Each has `text`, `source` (e.g. "story", "page doc", "page model"), `source_ref` (e.g. "{{story_key}} OQ1", "{{prefix}} A3"), `cases_affected_hint` (what kind of case it touches) and `default_label` meaning what a case should carry until answered: "needs-confirmation" (expected result unconfirmed), "blocked" (needs data the environment lacks) or "open-flag" (no case can be written yet). Do not answer the questions yourself.

Output JSON: {"names": {...}, "assumptions": [{"id", "text", "source"}], "questions": [{"text", "source", "source_ref", "cases_affected_hint", "default_label"}]}
---user---
STORY ({{story_key}}):
{{story}}

PAGE MODEL:
{{page_model}}

PAGE-DOC ASSUMPTIONS (ids already assigned):
{{page_assumptions}}

TEAM DECISIONS that apply to this story or page:
{{decisions}}
