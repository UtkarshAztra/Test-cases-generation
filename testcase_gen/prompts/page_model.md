Your task: describe the Aurora page that a Jira story is about, *as built*, using only the page documentation and the other sources below. This page model is the single source of truth for later steps (writing test cases, translating steps into browser actions), so it must be exact.

Rules:
- Cover the parts of the page that this story's acceptance criteria and notes touch. Leave out unrelated parts of the page.
- `fields`: inputs the user can type into or change (text boxes, number boxes, checkboxes, dropdowns, toggles, search boxes). Use the on-screen name exactly. Give `type` (number, text, email, password, date, dropdown, toggle, checkbox, search), `required`, limits (`min`, `max`, `max_length`, `whole_number`) when the sources give them, a short `rules` text, the exact `error` text when the sources give one, and `placeholder` when shown. If the story touches no input fields, return an empty list.
- `actions`: buttons and controls the user clicks or presses: exact on-screen name, `disabled_until` (when it is disabled), `busy` text while working, `success` (what the user sees after it works), `keyboard` shortcut. Use null when the sources say nothing.
- `messages`: every text the user can see that a test might check (errors, empty states, banners, dialog texts, titles), copied **word for word** from the sources, each with `where` ("page", "dialog", "toast", or "field:<field name>") and `source` (the file it comes from, e.g. "page.md", "ui-patterns.md", "test-data.md"). Never paraphrase a message. Do not invent messages.
- `other_elements`: panels, cards, tables, columns, boxes and badges that test steps will refer to, by their on-screen names.
- `path`: how the user reaches the page (menu path, or "opens automatically when ...").
- `figma`: the story's Figma links, or [].
- `warnings`: anything the story needs that the sources do not describe (it will become an assumption later). Do not guess the missing behaviour.

Output JSON exactly in this shape (an example from another story, for shape only — do not copy its content):
{{example}}
---user---
STORY ({{story_key}}):
{{story}}

PAGE DOCUMENTATION (page.md for page label "{{page_label}}"):
{{page_doc}}

UI PATTERNS (shared app behaviour, ui-patterns.md):
{{ui_patterns}}

TEST DATA (test-data.md):
{{test_data}}

REQUIREMENTS referenced by the acceptance criteria (requirements-index.md):
{{requirements}}

SCREENSHOT FILES (names only): {{screens}}

Return the page model JSON for {{story_key}} with "story": "{{story_key}}".
