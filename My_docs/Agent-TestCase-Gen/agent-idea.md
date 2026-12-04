# TestCase-Gen Agent: Plan

An agent that reads **one Jira story** for **Aurora** (a web UI) and writes **every UI test case that applies** to it. The cases are in QMetry's test case format and saved as an Excel file that is ready to import.

- **UI testing only.** It tests what a user sees and does on screen (black-box). It never needs the app's code, and it doesn't write security, backend, API or performance tests.
- **Story level only for now.** Feature-level and increment-level test cases come later.
- **No fixed number of cases.** The agent writes as many cases as the story needs. Every acceptance criterion gets at least one case.
- **Detailed steps.** Every step can be followed exactly by someone who has never seen Aurora.

---

## 1. Input and output

### Input

| Input | Required | Notes |
|---|---|---|
| **Jira story (JSON)** | Yes | Story text ("As a …, I want …, so that …") + acceptance criteria. See `phase0/jira-input/jira-story-input-format.md` |
| **Figma screens** | No | Link or exported images. When given, the agent adds "screen matches the Figma design" cases |

### Knowledge (local folders for now)

| Source | What it gives the agent | Status |
|---|---|---|
| **UI docs** | Turned into a page model: how to reach the page, fields, buttons, messages. Text description + screenshots | Format **to be confirmed** with the team |
| **Previous test cases** | Few-shot examples: how the team names cases, words steps and sets priority | Demo set in `phase0/knowledge/previous_test_cases/` (QMetry export format) |
| **Playbook** | Rules for writing UI test cases (section 4) | In this plan |
| **QMetry settings** | Allowed priorities, categories, labels, fields | Demo values in `My_docs/qmerty-demo-settings/` |

### Output

| File | What it contains |
|---|---|
| `<story>-testcases.xlsx` | All test cases in QMetry's Excel import layout, one row per step |
| `<story>-testcases.json` | The same cases as JSON (used by the app and later integrations) |
| `<story>-review.md` | Reviewer report: acceptance-criteria coverage, UI type coverage, open flags, assumptions |

There is no direct "Push to QMetry" for now. A person imports the Excel file into QMetry. The direct push comes later (section 9).

---

## 2. How it works

```
 Jira story JSON                           Knowledge (local folders)
 (story + acceptance criteria              ├─ UI docs (text + screenshots)
  + Figma if any)                          ├─ Previous test cases (QMetry export)
        │                                  └─ Playbook (UI test types, rules)
        ▼                                          │
 1. Read        → story input + page model  ◄──────┤
        ▼                                          │
 2. Map the UI  → path to page, elements, assumptions A1, A2…
        ▼                                          │
 3. Plan        → UI test types that apply + ≥1 case per acceptance criterion
        ▼                                          │
 4. Write       → detailed cases, styled like the previous test cases ◄──┘
        ▼
 5. Reflect     → reviewer agent: quality rules + missing UI test types → flags
        │           (generator fixes flags, max 2 rounds)
        ▼
 6. Export      → Excel (QMetry import layout) + review report
        ▼
    Human review → import the Excel into QMetry (status "New")
```

### Step details

1. **Read the story.** Clean the Jira JSON into the story input (key, story, numbered acceptance criteria `AC1…ACn`, Figma links). Combine it with the UI docs for that page to get a **page model**:

   ```json
   {
     "story": "AUR-101",
     "page": "Supply Protection",
     "path": "Left menu > Supply Protection",
     "fields": [
       {"name": "Plan name", "type": "text", "required": true, "max_length": 50},
       {"name": "Protection level", "type": "number", "required": true, "min": 0, "max": 10, "whole_number": true,
        "error": "Enter a whole number from 0 to 10"}
     ],
     "actions": [{"name": "Save", "disabled_until": ["Plan name", "Protection level"], "success": "Plan saved"}],
     "other_elements": ["Saved plans panel (right side)"],
     "figma": ["https://www.figma.com/design/DEMO0000/Aurora-UI?node-id=101-1"]
   }
   ```

2. **Map the UI.** Work out how the user reaches the page and what is on it. Anything the story, UI docs and Figma don't say is guessed and written down:

   | ID | Assumption |
   |---|---|
   | A1 | The user is already logged in, and the left menu is visible on every page |
   | A2 | Field errors appear right under the field when the user leaves the field |

3. **Plan.** Check every UI test type in the playbook (4.1) against the page model and pick the ones that apply. Plan **at least one case per acceptance criterion**, then add the cases the playbook's field and page patterns call for. There is no cap on the number of cases.

4. **Write.** Find the 2–3 most similar previous test cases and use them as examples of style: naming, step detail, priority. Write each case with one goal, preconditions, numbered steps, input data and an expected outcome for every step.

5. **Reflect (reviewer agent).** A separate LLM call acts as the reviewer (LLM-as-judge). It checks:
   - every acceptance criterion has at least one case;
   - every **UI** test type that applies has at least one case. It flags missing **UI** types only, and never security, integration, performance or other out-of-scope types;
   - every case passes the quality rules (4.4).

   The generator fixes the flags (adds or rewrites cases). After at most 2 rounds, any flags still open go into the review report for a person to decide.

   Example reviewer output:

   ```json
   {
     "story": "AUR-101",
     "ac_coverage": {"AC1": ["TC1"], "AC2": ["TC4"], "AC3": ["TC5", "TC6"], "AC4": ["TC7", "TC8", "TC9", "TC10"], "AC5": ["TC2", "TC11", "TC12"], "AC6": ["TC3"]},
     "ui_type_coverage": [
       {"type": "Boundary value", "applies": true, "why": "Protection level 0–10; Plan name max 50", "cases": ["TC6", "TC7", "TC8"]},
       {"type": "Visual / layout", "applies": true, "why": "Figma link given", "cases": []},
       {"type": "Responsive", "applies": false, "why": "No screen sizes in the story or project settings", "cases": []}
     ],
     "flags": [
       {"type": "Visual / layout", "reason": "Figma screens were given but no case compares the page with them",
        "fix": "Add: Supply Protection page matches the Figma design"}
     ],
     "quality_issues": [
       {"case": "TC9", "rule": "Every expected outcome is clearly pass or fail", "detail": "Step 3 says 'value is handled correctly'"}
     ]
   }
   ```

6. **Export.** Write the Excel file (QMetry import layout), the JSON and the review report. A person reviews the cases and imports the Excel file into QMetry with status "New".

---

## 3. Knowledge sources

### 3.1 UI docs (format to be confirmed)

One folder per page with a text description (`page.md`: path to the page, fields, buttons, messages) and optional screenshots (`screens/*.png`). Screenshots help the agent name buttons and messages exactly as they appear. If a page has no UI docs, the agent uses only the story and Figma, and writes down its guesses as assumptions.

### 3.2 Previous test cases (few-shot examples)

These come from a QMetry export, one row per step:

| Entity Key | Summary | Priority | Status | Labels | Test Case Category | Est. (min) | Module | Requirement ID | Step No. | Step Description | Input Data | Expected Outcome |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AUR-TC-5 | Lead time of 0 and 366 days is rejected | Medium | Approved | suppliers, boundary, negative | Functional | 4 | Suppliers | AUR-042 | 1 | Enter a lead time just below the range. | 0 | "Enter a number from 1 to 365" is shown under Lead time (days). |
| | | | | | | | | | 2 | Click Save. | | The form stays open. No supplier is added. |

For each new story, the agent picks the most similar previous cases (same page type or same test type) and puts them in the prompt as examples. The demo set (8 cases for older Aurora pages) is in `phase0/knowledge/previous_test_cases/`.

### 3.3 Playbook

See section 4. It can be packaged as a Claude Code skill. Improving the playbook improves the output without changing the agent code.

---

## 4. Test-writing playbook

### 4.1 UI testing types

**Only the types in this table count as UI testing.** The agent picks from this list only, and the reviewer checks coverage against this list only. The "Applies when" column is the rule both agents use.

| # | UI test type | What it checks | Applies when | Example (AUR-101, Supply Protection) | Output |
|---|---|---|---|---|---|
| 1 | Smoke | The page opens and its main parts are there | Always | Page opens; both fields and Save are visible | Cases |
| 2 | Functional (UI behaviour) | Each action does what the story says, as seen on screen | Every action or acceptance criterion | Saving a valid plan shows "Plan saved" | Cases |
| 3 | Form validation | Required fields, formats, error messages | Any input field with a rule | Save disabled while Plan name is empty | Cases |
| 4 | Negative input | Wrong or unexpected input is handled | Any input field | "abc" or 2.5 in Protection level is rejected | Cases |
| 5 | Boundary value | Values at and just past the limits | A field has a min/max or length limit | 0 and 10 accepted; −1 and 11 rejected | Cases |
| 6 | Equivalence partitioning | One value from each group of inputs that behave the same | A field has a range or categories | −5 rejected, 5 accepted, 18 rejected | Cases |
| 7 | UI flow | A user journey across pages, tabs or dialogs | The story moves the user between screens or steps | Dashboard card → Saved Plans with the filter set (AUR-106) | Cases |
| 8 | UI states and messages | Empty states, disabled buttons, dialogs, tooltips, success and error messages | The story mentions a message, dialog or disabled/empty state | "No plans match your search" (AUR-103) | Cases |
| 9 | Visual / layout (incl. Figma match) | Elements are placed and look as designed | Figma is given, or the story describes position or look | Page matches the Figma frame; Save at bottom right | Cases |
| 10 | Accessibility | Keyboard use, focus order, labels, messages tied to fields | Always (at least one case per page) | Fill and save the form with the keyboard only | Cases |
| 11 | Responsive | Layout at different screen widths | The story or project lists screen sizes or devices | Cards in a 2 + 1 layout at 768 px (AUR-106) | Cases |
| 12 | Cross-browser | Same behaviour in each supported browser | The project lists supported browsers | Save works in Chrome and Edge | Cases |
| 13 | Display formats / localization | Date, number and language display | The story mentions a format or more than one language | "Last updated" shows 30-Nov-2026 16:45 (AUR-106) | Cases |
| 14 | Usability | The page is clear and easy to use | New or redesigned page | Labels and messages are clear to a first-time user | Checklist (not flagged) |

**Not UI testing: out of scope.** The agent doesn't plan these types, and the reviewer never flags them as missing:

| Type | Why it is out |
|---|---|
| Security (access control, injection, session timeout) | Not UI testing; handled by a separate security process |
| Integration / backend / API | Tests systems behind the screen, not the screen |
| Performance / load | Needs tools and timings, not manual UI steps |
| Regression, sanity | These are re-runs of existing cases, picked at release time using labels, not new cases |
| Data-driven | A way of running tests; its values are already covered by the boundary and equivalence cases |
| Exploratory, UAT | Unscripted or business-user activities |

> If an acceptance criterion itself asks for something on screen that sounds like security, it is still covered as a UI case. For example, AUR-102 AC6: "After 5 failed attempts … the account is locked" message. The agent tests what the user **sees**, and doesn't add extra security testing.

### 4.2 Field patterns

| Field type | Scenarios |
|---|---|
| Number | valid, empty, min, max, min − 1, max + 1, one value inside / below / above the range, decimal, text |
| Text | valid, empty, only spaces, max length, max length + 1, special characters |
| Email | valid, empty, missing "@", missing domain |
| Date | valid, empty, wrong format, invalid date (31-Feb) |
| Dropdown | each option, default value |
| Toggle | on, off, effect on other fields |
| Search box | match, no match (empty state), case, max length, clear |
| Save button | disabled until valid, normal save, double click, no changes |

### 4.3 Page patterns

**Login page**

| # | Scenario | Expected result |
|---|---|---|
| 1 | Both fields empty | Required message under each field |
| 2 | Only password entered | Required message under Email |
| 3 | Only email entered | Required message under Password |
| 4 | Invalid email format | Format message under Email |
| 5 | Wrong email or password | One general error; doesn't say which field is wrong |
| 6 | Correct email and password | Next page (Dashboard) opens |
| 7 | Password show/hide | Masked by default; the eye icon toggles it |
| 8 | Enter key | Works the same as clicking Log in |

Other patterns: form/settings page (save, cancel, unsaved-changes dialog), list with search and filter (match, no match, combined filters, clear), delete with confirmation (confirm, cancel, Esc, disabled delete), dashboard cards (counts, links, empty state).

### 4.4 Quality rules

- One goal per test case.
- Preconditions are stated (e.g. "user is logged in and is on the Supply Protection page").
- Steps are numbered, short and say exactly where to click or type, using the on-screen names.
- Exact test data is given wherever input is needed.
- Every expected outcome is clearly pass or fail and names the exact message or state.
- No vague words such as "works", "correctly", "properly" or "as expected".
- Cases are independent and repeatable.
- Every case lists the acceptance criteria it covers (in the Description).

### 4.5 Priority rules

| Priority | Covers |
|---|---|
| Critical | Main purpose of the story: the page opens, the main action works |
| High | Each acceptance criterion's main check, data kept after saving |
| Medium | Validation, boundaries, negative input, messages and states |
| Low | Layout, Figma match, cosmetic issues |

---

## 5. Output format

### Fields

The **minimum** needed is name, description, priority and detailed steps. The other fields are filled when they can be.

| QMetry field | Filled with | Needed |
|---|---|---|
| Summary | Short name with one goal | Yes |
| Description | Goal, preconditions, acceptance criteria covered, assumptions used | Yes |
| Priority | From the priority rules | Yes |
| Steps | One row per step: Step Description, Input Data, Expected Outcome | Yes |
| Labels | Page label (from Jira labels) + UI test type | Optional |
| Status | Always `New` | Optional |
| Test Case Category | From the project list (e.g. Functional, Smoke, Accessibility) | Optional |
| Estimated Time (In Minutes) | About 1 minute per step, rounded up | Optional |
| Module (user-defined field) | Jira component | Optional |
| Requirement ID (user-defined field) | Jira story key, e.g. `AUR-101` | Optional |
| Owner | Left empty for the Testing Lead | — |

> QMetry marks cases imported from Excel as **Manual**, which is what we want. See section 9 for the open point on API imports.

### Example: one test case (JSON)

```json
{
  "id": "TC8",
  "summary": "Protection level of -1 and 11 is rejected",
  "priority": "High",
  "labels": ["supply-protection", "boundary", "negative"],
  "status": "New",
  "category": "Functional",
  "estimated_minutes": 5,
  "module": "Supply Protection",
  "requirement_id": "AUR-101",
  "description": "Goal: values just outside 0–10 are rejected.\nCovers: AC4.\nPreconditions: user is logged in to Aurora.\nAssumptions: A1, A2.",
  "steps": [
    {"step": "In the left menu, click \"Supply Protection\".", "input": "", "expected": "The Supply Protection page opens with empty Plan name and Protection level fields."},
    {"step": "Click in the Plan name field and type a name.", "input": "Boundary test plan", "expected": "The name is shown in the field."},
    {"step": "Click in the Protection level field, type the value, then press Tab.", "input": "-1", "expected": "\"Enter a whole number from 0 to 10\" is shown under Protection level. Save stays disabled."},
    {"step": "Clear the Protection level field, type the value, then press Tab.", "input": "11", "expected": "\"Enter a whole number from 0 to 10\" is shown under Protection level. Save stays disabled."},
    {"step": "Look at the Saved plans panel.", "input": "", "expected": "No plan named \"Boundary test plan\" is listed."}
  ]
}
```

### Example: the same case as Excel rows (QMetry import layout)

| Summary | Description | Priority | Status | Labels | Test Case Category | Est. (min) | Module | Requirement ID | Step No. | Step Description | Input Data | Expected Outcome |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Protection level of -1 and 11 is rejected | Goal: … Covers: AC4 … | High | New | supply-protection, boundary, negative | Functional | 5 | Supply Protection | AUR-101 | 1 | In the left menu, click "Supply Protection". | | The Supply Protection page opens … |
| | | | | | | | | | 2 | Click in the Plan name field and type a name. | Boundary test plan | The name is shown in the field. |
| | | | | | | | | | 3 | Click in the Protection level field, type the value, then press Tab. | -1 | "Enter a whole number from 0 to 10" is shown … |
| | | | | | | | | | 4 | Clear the field, type the value, then press Tab. | 11 | "Enter a whole number from 0 to 10" is shown … |
| | | | | | | | | | 5 | Look at the Saved plans panel. | | No plan named "Boundary test plan" is listed. |

The template with these columns is in `My_docs/qmerty-demo-settings/qmetry-import-template.xlsx`. Match the column names to the real QMetry project before the first import.

---

## 6. Full example: AUR-101 "Save a supply protection plan"

**Story:** As a planner, I want to save my supply protection plan, so that I can reuse it later.

| AC | Acceptance criterion |
|---|---|
| AC1 | A Save button is visible at the bottom right of the Supply Protection page |
| AC2 | Save stays disabled until both Plan name and Protection level are filled |
| AC3 | Plan name is required, up to 50 characters |
| AC4 | Protection level accepts whole numbers 0–10 only; otherwise "Enter a whole number from 0 to 10" |
| AC5 | After Save, "Plan saved" appears and the plan is added to the top of the Saved plans panel |
| AC6 | A saved plan is still listed after the page is refreshed |

**Test cases the agent writes (UI only, no cap):**

| # | Summary | UI test type | Priority | Covers |
|---|---|---|---|---|
| TC1 | Supply Protection page opens with both fields and the Save button | Smoke | Critical | AC1 |
| TC2 | Save a plan with a valid name and protection level | Functional | Critical | AC5 |
| TC3 | Saved plan is still listed after refreshing the page | Functional | High | AC6 |
| TC4 | Save stays disabled until both fields are filled (each order) | Form validation, UI states | High | AC2 |
| TC5 | Plan name with only spaces is treated as empty | Negative input | Medium | AC2, AC3 |
| TC6 | Plan name of 50 characters is accepted; a 51st character can't be typed | Boundary value | Medium | AC3 |
| TC7 | Protection level of 0 and 10 is accepted | Boundary value | Medium | AC4 |
| TC8 | Protection level of -1 and 11 is rejected | Boundary value | High | AC4 |
| TC9 | Protection level -5, 5 and 18: only 5 is accepted | Equivalence partitioning | Medium | AC4 |
| TC10 | Protection level "abc" and 2.5 are rejected | Negative input | Medium | AC4 |
| TC11 | Clicking Save twice quickly saves the plan only once | Functional | Medium | AC5 |
| TC12 | The newest plan appears at the top of the Saved plans panel | Functional | Medium | AC5 |
| TC13 | The error message disappears after a valid value is entered | UI states and messages | Medium | AC4 |
| TC14 | Supply Protection page matches the Figma design | Visual / layout | Low | AC1, Figma |
| TC15 | Fill and save a plan using the keyboard only | Accessibility | Medium | AC1–AC5 |

Checklist (not cases): usability of labels and messages on the new page.

**Reviewer result:**

| UI test type | Applies? | Why | Cases |
|---|---|---|---|
| Smoke | Yes | Always | TC1 |
| Functional | Yes | Save action | TC2, TC3, TC11, TC12 |
| Form validation | Yes | Required fields | TC4 |
| Negative input | Yes | Two input fields | TC5, TC10 |
| Boundary value | Yes | 0–10 and 50 chars | TC6, TC7, TC8 |
| Equivalence partitioning | Yes | Range 0–10 | TC9 |
| UI flow | No | One page only | — |
| UI states and messages | Yes | Disabled Save, error and success messages | TC4, TC13 |
| Visual / layout | Yes | Figma given | TC14 (added after the first review flagged it) |
| Accessibility | Yes | Always | TC15 |
| Responsive | No | No screen sizes given | — |
| Cross-browser | No | No browser list in project settings yet | — |
| Display formats | No | No formats in the story | — |

All 6 acceptance criteria are covered and no flags are open. No security case was written or flagged, because security is out of scope.

---

## 7. Build plan

| Phase | Goal | Deliverable |
|---|---|---|
| **0. Claude Code baseline (now)** | No agent yet. Use Claude Code with the playbook, the 6 synthetic Aurora stories and the demo previous test cases to write test cases and run the reviewer check by hand | One Excel file + review report per story; a small "gold" set; a tuned playbook |
| **1. MVP agent** | Python agent that runs steps 1–6 on a Jira story JSON file. The generator and the reviewer are separate LLM calls | Excel + JSON + review report per story |
| **2. Simple app** | UI: load stories (from a file now, from Jira later) → pick a story → **Generate test cases** → review and edit → **Download Excel** | Working app on local data |
| **3. Integrations (when access is given)** | Live Jira fetch; direct **Push to QMetry** after the checks in section 9; hand "Ready" cases to a UI automation agent (Stage 2) | Jira + QMetry connectors |

### Phase 0 data (already created)

```
phase0/
├── jira-input/
│   ├── aurora-jira-stories.json      # 6 synthetic stories, Jira REST API shape
│   ├── story-input.schema.json       # cleaned story shape the agent reads
│   └── jira-story-input-format.md    # field mapping + example
└── knowledge/
    ├── previous_test_cases/
    │   ├── aurora-previous-test-cases.xlsx   # 8 demo cases, QMetry export layout
    │   └── aurora-previous-test-cases.json
    └── ui_docs/README.md             # proposed format (text + screenshots), to confirm
```

### Suggested project layout (Phase 1)

```
testcase_gen/
├── knowledge/
│   ├── ui_docs/                # <page>/page.md + screens/*.png
│   ├── previous_test_cases/    # QMetry exports
│   └── playbook/
│       ├── ui_test_types.md    # section 4.1 (in-scope + out-of-scope lists)
│       ├── field_patterns.md
│       ├── page_patterns.md
│       ├── quality_rules.md
│       └── priority_rules.md
├── config/
│   └── qmetry_settings.json    # priorities, categories, labels, UDFs, supported browsers/sizes
├── agent/
│   ├── read_story.py           # step 1: Jira JSON → story input + page model
│   ├── map_ui.py               # step 2: path, elements, assumptions
│   ├── plan_cases.py           # step 3: UI types that apply + cases per AC
│   ├── write_cases.py          # step 4: write cases using previous test cases as examples
│   ├── review_cases.py         # step 5: reviewer agent (quality + missing UI types)
│   └── export_excel.py         # step 6: Excel + JSON + review report
├── schemas/
│   ├── story_input.schema.json
│   └── test_case.schema.json
└── run.py
```

### Example run

```bash
python run.py --stories phase0/jira-input/aurora-jira-stories.json --story AUR-101 --out out/
```

```
Story AUR-101: 6 acceptance criteria, Figma: yes
Page model: 2 fields, 1 action; assumptions: 2 (A1–A2)
UI types that apply: 10 of 14
Cases written: 14 → 15 after review
Review round 1: 1 flag (Visual / layout), 1 quality issue → fixed
Review round 2: 0 flags
Written: out/AUR-101-testcases.xlsx, out/AUR-101-testcases.json, out/AUR-101-review.md
```

---

## 8. Measuring quality

| Metric | How | Suggested target |
|---|---|---|
| Acceptance-criteria coverage | Share of ACs with at least one case | 100% |
| UI type coverage | Open reviewer flags after review | 0 (or each one checked by a person) |
| Match with gold set | Share of gold-set scenarios the agent also writes | ≥ 80% |
| Quality | Share of cases that pass all quality rules | ≥ 90% |
| Acceptance | Share of cases accepted without major edits | Track per story |
| Time saved | Minutes per story vs writing by hand | Track per story |

---

## 9. To check later and open questions

**To check later (no QMetry access yet):**

1. **QMetry version and API.** QMetry for Jira (QTM4J) or QMetry Test Management Cloud v8? The create-test-case payloads differ. In Cloud, priority, status, type and similar fields are numeric IDs, so a push step has to map our labels to those IDs.
2. **Testing Type on API import.** QMetry marks cases created through the Automation API as **Automated**, but these cases are manual. Confirm how a direct push sets Testing Type before building it. Until then, use Excel import (which is marked Manual).

**Open questions:**

3. UI docs: do they exist for Aurora, in what format, and do they include screenshots? (Proposed: text + screenshots per page.)
4. Previous test cases: where do the real ones come from (QMetry export?), and what are the real export columns?
5. Which browsers and screen sizes does Aurora support? This decides when the cross-browser and responsive types apply.
6. How should coverage be scored: a pass/flag per UI type, or a percentage?
7. What are the real QMetry lists: priority, category, labels and user-defined fields?
8. Who reviews the generated cases before they are imported?
