> **⚠ Outdated (30 Nov 2026):** `aurora-jira-stories.json` and the examples below describe made-up pages. Use **`aurora-jira-stories-real.json`** instead: its stories match the real Aurora pages (Login, Supply Protection).

# Jira story input format

> **Demo / synthetic.** There is no Jira access yet. `aurora-jira-stories.json` contains 6 made-up Aurora stories in the shape of Jira's REST API. Custom field IDs, URLs and Figma links in it are placeholders.

The agent takes **one Jira story** at a time. Each story is read in two stages:

1. **Raw Jira JSON** is what Jira returns (`GET /rest/api/2/search?jql=project=AUR AND issuetype=Story&expand=names`).
2. **Story input** is the same story cleaned into a small, fixed shape (`story-input.schema.json`). The agent only ever reads this shape.

## 1. Where each value comes from

| Story input field | Raw Jira field | Notes |
|---|---|---|
| `key` | `issues[].key` | e.g. `AUR-101` |
| `product` | `fields.project.name` | `Aurora` |
| `summary` | `fields.summary` | becomes the case-name prefix context |
| `story.as_a` / `i_want` / `so_that` | first sentence of `fields.description` | "As a …, I want …, so that …" |
| `notes` | rest of `fields.description` | page name, layout hints |
| `acceptance_criteria[]` | `fields.customfield_10100` (name: "Acceptance Criteria") | one numbered line → one `AC<n>` |
| `open_questions[]` | `fields.customfield_10102` (name: "Open Questions") | optional; one numbered line → one `OQ<n>`. "(… A12 …)" → `source_assumption`; "possible defect" → `possible_defect: true` |
| `figma[]` | `fields.customfield_10101` (name: "Figma Link") | optional; `null` when there are no screens |
| `page_labels[]` | `fields.labels` | reused as QMetry page labels |
| `components[]` | `fields.components[].name` | reused as the QMetry "Module" field |
| `priority` | `fields.priority.name` | |
| `epic` | `fields.parent` | for context only |

The custom field IDs differ between Jira sites. Find them by name using the `names` block that `expand=names` returns, and never hard-code the IDs.

## 2. Example: AUR-101 as story input

```json
{
  "key": "AUR-101",
  "product": "Aurora",
  "summary": "Save a supply protection plan",
  "story": {
    "as_a": "planner",
    "i_want": "to save my supply protection plan",
    "so_that": "I can reuse it later"
  },
  "notes": "Page: Supply Protection (left menu > Supply Protection). The page has a Plan name field, a Protection level field and a Save button. Saved plans are listed in the Saved plans panel on the right side of the same page.",
  "acceptance_criteria": [
    {"id": "AC1", "text": "A Save button is visible at the bottom right of the Supply Protection page."},
    {"id": "AC2", "text": "The Save button stays disabled until both Plan name and Protection level are filled."},
    {"id": "AC3", "text": "Plan name is required and allows up to 50 characters."},
    {"id": "AC4", "text": "Protection level accepts whole numbers from 0 to 10 only. Any other value shows the message \"Enter a whole number from 0 to 10\" under the field."},
    {"id": "AC5", "text": "After clicking Save, the message \"Plan saved\" appears and the plan is added to the top of the Saved plans panel."},
    {"id": "AC6", "text": "A saved plan is still listed in the Saved plans panel after the page is refreshed."}
  ],
  "figma": ["https://www.figma.com/design/DEMO0000/Aurora-UI?node-id=101-1"],
  "page_labels": ["supply-protection"],
  "components": ["Supply Protection"],
  "priority": "High",
  "epic": "AUR-100 Supply protection planning"
}
```

## 3. The 6 synthetic stories

| Key | Summary | Page | ACs | Figma | UI types it should exercise |
|---|---|---|---|---|---|
| AUR-101 | Save a supply protection plan | Supply Protection | 6 | Yes | smoke, functional, validation, boundary, equivalence, negative, visual (Figma), accessibility |
| AUR-102 | Log in to Aurora | Login | 7 | No | functional, validation, negative, UI error messages, accessibility (keyboard/Enter) |
| AUR-103 | Search and filter saved plans | Saved Plans | 7 | No | functional, boundary (100 chars), empty state, combined filters |
| AUR-104 | Delete a saved plan | Saved Plans | 6 | No | functional, dialogs (cancel/Esc), disabled state + tooltip, keyboard focus |
| AUR-105 | Edit notification settings | Settings > Notifications | 7 | Yes | toggles, conditional validation, unsaved-changes flow, visual (Figma) |
| AUR-106 | View plan summary cards on the Dashboard | Dashboard | 6 | No | functional, UI flow (card → filtered list), date format, responsive (tablet), empty state |

Together the stories cover most of the in-scope UI testing types in the playbook. That makes it easy to see in Phase 0 whether the agent picks the right ones.
