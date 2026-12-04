# Phase 0 data (Demo / synthetic)

Everything in this folder is **made up** for Phase 0. There is no Jira or QMetry access yet, and no real previous test cases.
Product: **Aurora**, a web UI for supply protection planning.

| Path | What it is |
|---|---|
| `jira-input/aurora-jira-stories.json` | 6 synthetic Aurora stories in Jira REST API v2 search-response shape (story text + acceptance criteria, optional Figma link) |
| `jira-input/story-input.schema.json` | The cleaned-up "story input" shape the agent reads |
| `jira-input/jira-story-input-format.md` | How raw Jira fields map to the story input, with an example |
| `knowledge/previous_test_cases/aurora-previous-test-cases.xlsx` | 8 demo previous test cases (older Aurora features) as a QMetry export, used as few-shot examples |
| `knowledge/previous_test_cases/aurora-previous-test-cases.json` | The same 8 cases as JSON |
| `knowledge/ui_docs/README.md` | Proposed UI docs format (text + screenshots). To be confirmed |

The playbook is in [`../agent-idea.md`](../agent-idea.md) §4. The QMetry import template and demo settings are in [`../../qmerty-demo-settings/`](../../qmerty-demo-settings/).

**Phase 0 run (with Claude Code, no agent yet):** for each story in `aurora-jira-stories.json`, convert it to the story input, write all applicable UI test cases using the playbook and the previous test cases as examples, run the reviewer check, and save the result as an Excel file in the QMetry import layout.

The previous test cases cover older features (Suppliers, Profile), not the 6 new stories. That way they show the expected style without giving away the answers.
