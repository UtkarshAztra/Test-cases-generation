# Aurora TestCase-Gen: how Phase 0 was done, end to end

> **Deliverable for:** Testing Lead
> **Report written:** 3 Dec 2026 · **Packaged:** 4 Dec 2026
> **Package:** `TestCaseGen-Phase0-Deliverable.zip` (inputs, scripts, test cases, test results and this report)
>
> Phase 0 used Claude Code with a playbook and generator scripts. There is no standalone agent yet. All paths are relative to the root of the zip, which has the same layout as `My_docs`.

## Contents

1. [Overview](#1-overview)
2. [Inputs](#2-inputs)
3. [Generation flow](#3-generation-flow)
4. [Agents and roles](#4-agents-and-roles)
5. [Playbook and quality checks](#5-the-playbook-and-quality-checks-the-scripts-enforce)
6. [Irregularities and team answers](#6-irregularities-and-team-answers)
7. [Test run flow](#7-test-run-flow)
8. [How to build this agent](#8-how-to-build-this-agent)
9. [Open items](#9-open-items)
10. [File index (package contents)](#10-file-index-package-contents)

---

## 1. Overview

**What it does.** The TestCase-Gen agent reads one Jira story for Aurora, a web UI for supply protection planning. It then writes every **UI test case** that applies to that story: black-box tests of what a user sees and does on screen. It does not write security, API, backend or performance tests. Each case has a goal, preconditions, numbered steps, input data and an expected outcome for every step. The output is in QMetry's format and is saved as JSON, a review report and an Excel file ready to import.

**How Phase 0 was done.** There is no agent code yet. Claude Code followed the playbook in `Agent-TestCase-Gen/agent-idea.md`. It wrote the cases as Python data, one file per story, and `build.py` checked and exported them. The cases were then run on the dev environment with Playwright.

| Metric | Value |
|---|---|
| Stories | **5** (AUR-201 to AUR-205) |
| UI test cases | **83** |
| Steps | **374** (394 estimated minutes) |
| Acceptance criteria covered | **26 / 26** |
| Passed on the dev environment | **61** |
| Unexpected failures | **2** |

| Story | Title | Cases | Steps | ACs | Labels of note |
|---|---|---|---|---|---|
| AUR-201 | Sign in to Aurora with email and password | 29 | 100 | 5 of 5 | 12 known-defect, 1 run-last |
| AUR-202 | Open Supply Protection and switch between Plan window and Flex window | 11 | 48 | 6 of 6 | — |
| AUR-203 | Review at-risk SKUs in the alerts panel, distribution panel and table | 15 | 53 | 9 of 9 | 2 blocked |
| AUR-204 | Change Override, Reason and Ignore on recommendations and save them | 21 | 137 | 4 of 4 | 1 blocked, 1 needs-confirmation |
| AUR-205 | Approve all pending recommendations in one go | 7 | 36 | 2 of 2 | 1 known-defect, 5 not-repeatable |
| **Total** | | **83** | **374** | **26 of 26** | 13 known-defect, 3 blocked, 1 needs-confirmation, 5 not-repeatable, 1 run-last |

**Run on the dev environment (3 Dec 2026):** Pass **61** · Fail **2** · Known defect **10** · Needs confirmation **1** · Blocked **3** · Skipped **6**

---

## 2. Inputs

| Input | Folder / file | What is inside | Real or demo |
|---|---|---|---|
| Plan and playbook | `Agent-TestCase-Gen/agent-idea.md` | Agent plan: input/output, the 6-step flow, the playbook (14 UI test types, field patterns, page patterns, quality rules, priority rules), output format, build plan, metrics, open questions | Real (our design) |
| Jira stories (used) | `Agent-TestCase-Gen/phase0/jira-input/aurora-jira-stories-real.json` | 5 stories, AUR-201 to AUR-205, in Jira REST API v2 search-response shape: description, acceptance criteria (custom field), open questions, labels, components, priority. Each AC cites its source in the requirements index. | Synthetic stories written to match the real pages |
| Jira stories (old) | `…/jira-input/aurora-jira-stories.json` | 6 made-up stories, AUR-101 to AUR-106, for pages that are not built. Marked outdated and not used. | Demo |
| Story input schema | `…/jira-input/story-input.schema.json` | The cleaned story shape. Required: key, product, summary, story, acceptance_criteria. Optional: notes, figma, open_questions, page_labels, components, priority, epic. | Real (our format) |
| Jira field mapping | `…/jira-input/jira-story-input-format.md` | How raw Jira fields map to the story input. Custom fields are found by name through `expand=names`, never by hard-coded ID. | Real (our format) |
| Previous test cases | `Agent-TestCase-Gen/phase0/knowledge/previous_test_cases/` (.json and .xlsx) | 8 cases for older pages (Suppliers, Profile) in the QMetry export layout. Used as style examples only (naming, step detail, priority). | Demo |
| UI docs format proposal | `…/knowledge/ui_docs/README.md` | Proposed format: one folder per page with `page.md` and screenshots. Still to confirm. | Proposal |
| UI context pack | `testcase-gen-agent/context/` | Black-box docs taken from the Aurora code repository on 30 Nov 2026 (read only): app overview, pages index (32 routes), UI patterns, glossary, full page docs for Login and Supply Protection, requirements index (Login 5 safe ACs, Supply Protection 21), test data | Real (from the app) |
| Screenshots | `testcase-gen-agent/context/screenshots/` | 12 dev-environment screenshots plus a saved login API response, captured with Playwright on 30 Nov to 2 Dec 2026, with emails blurred. The list and status are in `SCREENSHOTS-TODO.md`. | Real (dev environment) |
| QMetry settings | `qmerty-demo-settings/` (.json, .md, import template .xlsx) | Allowed fields, priorities, status flow, categories, labels (pages, test types, status/run), Module and Requirement ID fields | Demo / assumed |
| Team decisions | `assumptions.md` and `build.py` (DECISIONS) | Round 1 and 2 answers (11 decisions in `build.py`) and the Round 3 decisions 1 to 4 in `assumptions.md` | Real |
| Figma screens | — | No Figma links for AUR-201 to AUR-205 (the field is null) | Not given |

> **Note:** The real stories are **synthetic** because there is no Jira access yet. However, every acceptance criterion comes from the "safe" list in `context/requirements-index.md`, which was checked against the built pages.

---

## 3. Generation flow

From a Jira story to JSON, a review report and the QMetry Excel file, in 8 steps.

```
Inputs: Jira story JSON · UI context pack · previous test cases · playbook · QMetry settings · team decisions
   │
   ▼
1. Read the story ............ story input: key, story text, AC1…ACn, open questions
   │
   ▼
2. Build the page model ...... path, fields, actions, messages, other elements
   │
   ▼
3. Map the UI and assumptions  exact on-screen names, assumptions (Login A1, SP A1…), questions for the team
   │
   ▼
4. Plan the UI test types .... applies / does not apply for each of the 14 types, with a reason; ≥1 case per AC
   │
   ▼
5. Write the cases ........... previous cases as style examples, via the tc() builder
   │  ▲
   ▼  │  back to step 5 (max 2 rounds)
6. Reviewer pass ............. AC coverage, missing UI types, quality rules → flags; generator fixes them
   │
   ▼
7. Export JSON ............... <story>-testcases.json
   │
   ▼
8. Review report + QMetry Excel  <story>-review.md · aurora-testcases.xlsx → a person reviews and imports (status New)
```

### Step 1: Read the story

| | |
|---|---|
| **Input** | Raw Jira JSON (`aurora-jira-stories-real.json`) |
| **What happens** | Clean each issue into the story input shape: "As a / I want / so that", numbered ACs, open questions (OQ1…), labels → page label, components → Module, key → Requirement ID. |
| **Output** | Story input (shape in `story-input.schema.json`). In the scripts, the ACs are the `ACS` list in each `s20N.py`. |
| **Done by** | Claude Code (by hand). `build.py` reads the story file only for the titles. |

### Step 2: Build the page model

| | |
|---|---|
| **Input** | Story input + `context/pages/login.md` or `supply-protection.md`, `ui-patterns.md`, `test-data.md`, screenshots |
| **What happens** | Describe the page as built: how to reach it, the fields with their rules and limits, actions (busy and success states), exact messages, other elements. |
| **Output** | `PAGE_MODEL` in each `s20N.py`. It is copied into the JSON and the review report. |
| **Done by** | Claude Code, written into `s201.py` to `s205.py` |

Excerpt: AUR-201 page model (short)

```json
{"story": "AUR-201", "page": "Login (Sign in)",
 "path": "Opens by itself when signed out; address AURORA_URL/login",
 "fields": [{"name": "Email", "type": "email text box", "required": true, "max_length": 254},
            {"name": "Password", "type": "password box (hidden)", "required": true, "max_length": 128}],
 "actions": [{"name": "Sign in", "busy": "Signing in…", "keyboard": "Enter in either box"}],
 "messages": ["Email and password are required.", "Invalid email or password", "email too long", "…"]}
```

### Step 3: Map the UI and assumptions

| | |
|---|---|
| **Input** | Page model, story open questions, page-doc assumptions |
| **What happens** | Use exact on-screen names (from the screenshots). Write down every guess as an assumption. Send the open questions to the team (rounds 1 to 3, section 6). Turn the answers into team decisions. |
| **Output** | Assumptions cited in each case's Description ("Assumptions: …"), the team decision list (`DECISIONS` in `build.py`) and `assumptions.md` |
| **Done by** | Claude Code + the team (questions and answers) |

### Step 4: Plan the UI test types

| | |
|---|---|
| **Input** | Page model + playbook section 4.1 (14 UI test types) + field and page patterns |
| **What happens** | For each UI type, decide "applies" or not and give the reason. Plan at least one case per AC, then add the cases the field and page patterns call for. There is no cap on the number of cases. |
| **Output** | `UI_TYPES` list in each `s20N.py`: (type, applies, why) |
| **Done by** | Claude Code |

### Step 5: Write the cases

| | |
|---|---|
| **Input** | Plan, page model, test data, previous test cases (style only), QMetry settings (labels, categories) |
| **What happens** | Each case is written with `tc(id, summary, priority, labels, category, goal, pre, covers, assumptions, steps, notes, extra_min, module, req, types)`. It builds the QMetry description (Test ID, Goal, Preconditions, Acceptance criteria covered, Assumptions, Notes), sets Status New and an empty Owner, and estimates about 1 minute per step. Shared steps such as opening the page, switching window, saving and refreshing are in `common.py`. |
| **Output** | `CASES` list in each `s20N.py`. IDs come from `c(n, …)` and stay stable when a case is removed. |
| **Done by** | `common.py` + `s201.py` to `s205.py` |

### Step 6: Reviewer pass (max 2 rounds)

| | |
|---|---|
| **Input** | The cases + ACs + UI type plan + quality rules |
| **What happens** | The automated checks in `build.py` (section 5) run, plus a reviewer read by Claude Code. Problems are fixed in the story files. Whatever is still open after round 2 becomes an "open flag" for a person. |
| **Output** | "Review rounds", "Open flags" and "Not written" sections in each review report |
| **Done by** | `build.py` `check()` + Claude Code acting as reviewer |

Examples of review-round fixes (from the review reports):

- AUR-201, round 1: merged the separate "unknown email" case into TC12, and added a reset sign-in to every case with a failed attempt.
- AUR-202, round 1: card checks now name the on-screen capitals, and TC11 (fast switching) was added.
- AUR-203, round 1: added TC03 ("No open alerts.") using unsaved Ignore ticks, so it runs on any data.
- AUR-204, round 1: added cleanup steps to every case that saves, and moved the Override-0 case to the Flex window.
- Round 2 in each story: no new findings.

### Step 7: Export JSON

| | |
|---|---|
| **Input** | Checked cases |
| **What happens** | `write_json()` writes the story key and title, the date, the page model, the ACs and the cases (with `ui_test_types`). |
| **Output** | `test-cases/AUR-20N-testcases.json` |
| **Done by** | `build.py` |

### Step 8: Review report and QMetry Excel

| | |
|---|---|
| **Input** | Cases, check results, flags, skipped items, review notes, team decisions |
| **What happens** | `write_review()` writes one Markdown report per story: summary counts, page model, AC coverage, UI type coverage, case list, decisions applied, review rounds, open flags, not written, needs-confirmation and run order. `write_xlsx()` writes one workbook in the QMetry import layout: a title row, a blank row, headers on row 3, one row per step. It also has a Summary sheet and a How to use sheet. |
| **Output** | `AUR-20N-review.md`, `aurora-testcases.xlsx` |
| **Done by** | `build.py`. Run `python build.py --dry-run` to check, or `--out <folder>` to compare. |

---

## 4. Agents and roles

Two roles: a generator that writes cases and a reviewer that judges them. In Phase 0, both were Claude Code plus the scripts.

| Role | Job | What it checks / produces | Playbook rules it uses |
|---|---|---|---|
| **Generator** | Steps 1 to 5: read the story, build the page model, map the UI, plan, write | Page model and assumptions · Which UI types apply, and why · At least 1 case per AC · Cases styled like the previous cases · Fixes the reviewer's flags | UI test types (4.1), field patterns (4.2), page patterns (4.3), priority rules (4.5), output format (section 5), team decisions |
| **Reviewer** (LLM-as-judge in the plan) | Step 6, separate from the generator, max 2 rounds | Every AC has a case · Every UI type that applies has a case (only UI types are flagged, never security, API, performance or other out-of-scope types) · Every case passes the quality rules · Anything left open goes to the review report | UI test types (in and out of scope), quality rules (4.4), priority rules (4.5) |
| **Person (Testing Lead)** | After export | Reads the review report, decides open flags, imports the Excel file into QMetry (status New) | — |
| **Test runner** (added in Phase 0) | Runs the cases on the dev environment | Pass / Fail / Blocked / Skipped per case, with screenshots (section 7) | Labels: known-defect, needs-confirmation, blocked, not-repeatable, run-last |

### UI test types: the 14 in scope

| # | UI test type | Applies when |
|---|---|---|
| 1 | Smoke | Always |
| 2 | Functional (UI behaviour) | Every action or AC |
| 3 | Form validation | Any input field with a rule |
| 4 | Negative input | Any input field |
| 5 | Boundary value | A field has a min/max or length limit |
| 6 | Equivalence partitioning | A field has a range or categories |
| 7 | UI flow | The story moves the user between screens |
| 8 | UI states and messages | Messages, dialogs, disabled or empty states |
| 9 | Visual / layout (incl. Figma) | Figma given, or position or look described |
| 10 | Accessibility | Always (at least one case per page) |
| 11 | Responsive | Screen sizes listed |
| 12 | Cross-browser | Supported browsers listed |
| 13 | Display formats / localization | A format or several languages mentioned |
| 14 | Usability | New or redesigned page (checklist, not flagged) |

**Out of scope:** security, integration / backend / API, performance / load, regression and sanity (these are re-runs), data-driven, exploratory and UAT.

### Field patterns and page patterns (short)

| Field type | Scenarios |
|---|---|
| Number | valid, empty, min, max, min−1, max+1, inside/below/above, decimal, text |
| Text | valid, empty, only spaces, max length, max+1, special characters |
| Email | valid, empty, missing "@", missing domain |
| Save button | disabled until valid, normal save, double click, no changes |
| Others | Date, Dropdown, Toggle, Search box (see agent-idea.md 4.2) |

**Login page pattern:** both empty, only password, only email, invalid email format, wrong email or password (one general message), correct sign-in, password show/hide, Enter key. Other page patterns: form/settings, list with search and filter, delete with confirmation, dashboard cards.

### Priority rules

| Priority | Covers |
|---|---|
| Critical | Main purpose: the page opens, the main action works |
| High | Each AC's main check, data kept after saving |
| Medium | Validation, boundaries, negative input, messages and states |
| Low | Layout, Figma match, cosmetic |

Result: Critical 6, High 24, Medium 49, Low 4 (sum of the five review reports).

---

## 5. The playbook and quality checks the scripts enforce

`build.py` `check()` runs these on every case. The build ends with OK, or lists the issues and ends with ISSUES (exit code 1).

### Quality rules (playbook 4.4)

- One goal per test case.
- Preconditions are stated.
- Steps are numbered, short and use on-screen names.
- Exact test data wherever input is needed.
- Every expected outcome is clearly pass or fail and names the exact message or state.
- No vague words such as "works", "correctly", "properly" or "as expected".
- Cases are independent and repeatable.
- Every case lists the ACs it covers.

### Automated checks in `build.py`

| Check | Rule |
|---|---|
| AC coverage | Every AC is covered by at least one case, and no case cites an unknown AC |
| Unique IDs | No duplicate test IDs |
| Vague words | No step or expected outcome contains: works, correctly, properly, as expected, appropriate, should work |
| Empty steps | Every step has a description and an expected outcome |
| Description parts | Contains "Goal:", "Preconditions:", "Acceptance criteria covered:" and "Assumptions:" |
| Page label first | The first label is `login` or `supply-protection` |
| known-defect | The label is present only if the description says "Known defect", and the other way round |
| not-repeatable | The description has the "Fresh recommendation data" precondition. A case that clicks Approve must carry this label. |
| blocked | The description says "can run only when …" |
| needs-confirmation | The description says "not a confirmed defect" |
| run-last | The description says "RUN LAST" |
| Credentials | A pattern check rejects anything that looks like a real email domain or a password value (only TEST_USER / TEST_PASSWORD placeholders allowed) |
| QMetry fields | Status is New and Owner is empty |
| UI type coverage | Every UI type marked "applies" has at least one case tagged with it, unless its reason starts with "Covered by" |

Excerpt: how a check looks in `build.py`

```python
for part in ("Goal:", "Preconditions:", "Acceptance criteria covered:", "Assumptions:"):
    if part not in c["description"]:
        issues.append(("description", c["id"], f"missing {part}"))
if "blocked" in c["labels"] and "can run only when" not in c["description"]:
    issues.append(("blocked", c["id"], "missing 'can run only when' precondition"))
```

### Labels used (from the QMetry demo settings)

| Group | Labels |
|---|---|
| Pages | login, supply-protection |
| Test types | smoke, functional, positive, negative, validation, boundary, equivalence, flow, ui-state, layout, responsive, accessibility |
| Status / run | known-defect, not-repeatable, run-last, blocked, needs-confirmation |

Modules: Authentication, Supply Protection. Requirement ID: `AUR-<number>`. Categories used: Functional, Smoke, Accessibility.

---

## 6. Irregularities and team answers

What did not match, what was asked, and how each answer changed the cases, from the old stories to round 3.

### Start: the old stories did not match the real pages

The 6 synthetic stories (AUR-101 to AUR-106) described pages that are not built, such as "Save a supply protection plan" and "Saved Plans". So 5 new stories, AUR-201 to AUR-205, were written from the real UI docs (`context/`), and each AC was traced to the requirements index. Many requirement docs in the repository were also out of date. For example, the old Supply Protection docs describe Store / D2C / Omni views and the built page does not.

### Round 1: questions to the team, and the answers

- **Dev data:** stale and random.
- **Unsaved edits lost** on window switch or refresh, with no warning: intended.
- **Partial save losing edits:** a defect.
- **Limits:** Override has no limit. Reason is limited to 500 characters.
- **Success and confirmation messages:** wanted, but not a priority.
- **Quantity 0** making Approve fail for all rows: a bug.
- **Amounts:** US dollars.

### Round 2: login messages, lockout, SSO, formats, Home card

- **Login message:** the team first said the page shows the server's message. The API check showed the server sends the text in the `message` field while the page reads `detail`, so the page always shows "Login failed". The **UI developer confirmed a fix**, so these cases are labelled known-defect.
- **Lockout:** defaults are 5 tries, 15 minutes and 20 requests per minute. The re-lock is intended.
- **SSO:** off in the dev environment, so no SSO cases.
- **Amount format:** there is no fixed format.
- **Home Supply Protection card:** dummy data, so no cases for its numbers.

### Lead's guidance

Test functionality, not numbers, so no data reset is needed.

### Round 3: decided by the case author and recorded in `assumptions.md` (2–3 Dec 2026)

1. **Account lock can't be tested in dev:** AUR-201-TC30 was removed. TC29 (5 wrong tries, then "Too many failed login attempts — try again later") is kept and runs last.
2. **Too-long email and password:** AUR-201-TC18 and TC20 expect "email too long" and "password too long" and are labelled known-defect. Dev showed "Login failed" while the server sent those texts.
3. **Exact numbers removed:** AUR-203-TC11 (7/8/14/15 days of cover) was removed. AUR-203-TC09 (frozen zone), AUR-203-TC12 (one value per colour group, added 3 Dec) and AUR-204-TC02 (quantity 0) are labelled **blocked**.
4. **Partial save:** AUR-204-TC17 is labelled **needs-confirmation**, so a failure is not a confirmed defect until the team answers.

### The 11 team decisions as applied in `build.py`

1. Login errors expect the server's own message; cases labelled known-defect.
2. Lockout uses the defaults (5 tries, 15 minutes); the case is marked Run last, with one successful sign-in afterwards.
3. Single sign-on is off in dev; no SSO cases.
4. Unsaved edits are lost with no warning on window switch, page leave or refresh (intended).
5. Partial save failure: the expected result is kept; labelled needs-confirmation.
6. Override has no maximum; the Reason limit is 500 characters.
7. No success or confirmation messages after Save or Approve.
8. Quantity 0 making Approve fail for all rows is a defect (known-defect).
9. Functionality, not numbers: amounts are only checked as shown.
10. The Home Supply Protection card is dummy data.
11. Approve cases: precondition "fresh recommendation data", labelled not-repeatable.

---

## 7. Test run flow

All 83 cases checked on the dev environment with Playwright on 3 Dec 2026: 61 passed, 2 unexpected failures, values restored after every save.

1. Load the 5 JSON files
2. Skip blocked and not-repeatable cases, and any case that breaks a safety rule
3. Run each case's steps in Chromium
4. Record the result and the failing step, and take a screenshot (emails blurred)
5. Clean up: restore values, clear the sign-in counter
6. Compare the data before and after
7. Write `results.xlsx` and the summary

### Safety rules

- **Never Approve:** no Approve click under any condition. The script also blocked Approve clicks on the page and Approve requests on the network as a safety net. No attempt happened.
- **Wrong sign-ins:** at most 4 in a row. In practice there were at most 2, each followed by one correct sign-in to clear the counter.
- **Restoring values:** after every Save case, the original Override and Ignore values were put back, saved and checked after a reload. The run would stop if a value could not be restored.
- **Data check:** every Plan and Flex row was recorded before the AUR-204 cases and compared after them. There were no differences.
- **Ignore:** ticked only where a case says so, then unticked or thrown away by a refresh.
- **Skipped:** blocked cases (3) and not-repeatable Approve cases (5). AUR-201-TC29 was skipped because it needs 5 wrong sign-ins in a row.
- **Credentials:** read from the local environment file, never printed or saved.

### Results per story

| Story | Passed | Failed | Known defect | Needs confirmation | Blocked | Skipped | Total |
|---|---|---|---|---|---|---|---|
| AUR-201 | 17 | 1 | 10 | 0 | 0 | 1 | 29 |
| AUR-202 | 11 | 0 | 0 | 0 | 0 | 0 | 11 |
| AUR-203 | 13 | 0 | 0 | 0 | 2 | 0 | 15 |
| AUR-204 | 18 | 1 | 0 | 1 | 1 | 0 | 21 |
| AUR-205 | 2 | 0 | 0 | 0 | 0 | 5 | 7 |
| **Total** | **61** | **2** | **10** | **1** | **3** | **6** | **83** |

### Unexpected failures

| Case | Expected | Actual |
|---|---|---|
| AUR-201-TC10 — **Fail** | An email of only spaces is sent and refused with "Invalid email or password" | The page treats it as empty and shows "Email and password are required." without sending. This is not the known "Login failed" defect, so the team needs to decide which behaviour is intended. |
| AUR-204-TC15 — **Fail** | A 501-character Reason is blocked or refused (limit 500) | The box takes 501 characters and Save works with no error. |

### Expected failures (known defect and needs confirmation)

- **Known defect** — AUR-201-TC11 to TC20: every refused sign-in shows "Login failed" instead of the server's message.
- **Needs confirmation** — AUR-204-TC17: "Failed to save 1 of 2 changes: …" shows only briefly. Then the page reloads, the error disappears and the failed row loses its edit. The valid row was saved.

### Data that could not be undone

The Reasons saved by AUR-204-TC05, TC14 (500 × "R"), TC15 (501 × "R"), TC16 and TC21 stay stored with those saves. The page has no way to delete a Reason. Override and Ignore values were all restored.

### Notes on the run method

- **Script fixes:** the first full run had 6 failures caused by the test script, not the app: focus timing, a line break in a heading, colour naming, the search-result click and a URL wait. The script was fixed and those 6 cases were run again; all passed.
- **Slow 3G:** set through the browser's network throttling. "Clear site data" was done by clearing cookies and browser storage.
- **Focus on the Email and Password boxes:** shown as a purple border, not an outline. This was counted as visible.
- **AUR-205-TC02:** step 5 was not run because it clicks Approve. Steps 1 to 4 passed.
- **The runner script** was a temporary file and is not included in this package.

---

## 8. How to build this agent

10 build steps, from config and knowledge folders to a test runner, with each component's input and output and what is still manual.

### Suggested folder layout

```
testcase_gen/
├── config/
│   └── qmetry_settings.json      # priorities, categories, labels, UDFs, browsers/sizes
├── knowledge/
│   ├── ui_docs/<page>/page.md     # + screens/*.png (like testcase-gen-agent/context/)
│   ├── previous_test_cases/       # QMetry exports (few-shot examples)
│   ├── decisions.md               # team answers (like assumptions.md)
│   └── playbook/                  # ui_test_types, field_patterns, page_patterns,
│                                  # quality_rules, priority_rules (.md)
├── schemas/
│   ├── story_input.schema.json
│   └── test_case.schema.json
├── agent/
│   ├── read_story.py     # 1  Jira JSON → story input
│   ├── page_model.py     # 2  story + UI docs → page model
│   ├── map_ui.py         # 3  names, assumptions, questions
│   ├── plan_cases.py     # 4  UI types that apply + cases per AC
│   ├── write_cases.py    # 5  generator (LLM)
│   ├── review_cases.py   # 6  rule checks + reviewer (LLM), max 2 rounds
│   └── export.py         # 7  JSON + review report + QMetry Excel
├── runner/
│   └── run_cases.py      # 8  Playwright runner with safety rules
├── out/                  # outputs per story
└── run.py
```

| # | Component | Input | Output | Phase 0 equivalent | Manual today |
|---|---|---|---|---|---|
| 1 | **Config and knowledge folders** | QMetry settings, UI docs, previous cases, playbook, decisions | Files the agent reads | `qmerty-demo-settings/`, `context/`, `previous_test_cases/`, `agent-idea.md` §4, `assumptions.md` | Writing the UI docs, getting team answers, real QMetry lists |
| 2 | **Story reader** | Raw Jira JSON (file now, API later) | Story input JSON (schema) | `jira-story-input-format.md` mapping | Yes: the stories were written and cleaned by hand |
| 3 | **Page model builder** | Story input + UI docs + screenshots | Page model JSON | `PAGE_MODEL` in `s20N.py` | Yes |
| 4 | **UI mapper** | Page model + open questions | Assumptions list, questions for the team | Assumptions in each case's description | Yes: questions and answers went through the team |
| 5 | **Planner** | Page model + playbook types and patterns | UI type plan (applies, why) + case list per AC | `UI_TYPES` in `s20N.py` | Yes |
| 6 | **Writer (generator)** | Plan + 2–3 similar previous cases + test data | Cases in the test-case schema | `tc()` in `common.py`, `CASES` in `s20N.py` | Yes: Claude Code wrote the data |
| 7 | **Reviewer** | Cases + ACs + plan + quality rules | Flags and fixes, max 2 rounds; open flags for a person | `check()` in `build.py` (automated) + reviewer read | The LLM judge part was done by hand |
| 8 | **Exporter** | Checked cases | JSON, review report, QMetry Excel | `write_json()`, `write_review()`, `write_xlsx()` | No (automated) |
| 9 | **Test runner** | Case JSON + environment + safety rules | results.xlsx, summary, screenshots | Temporary Playwright script (not kept) | The per-case scripts were written by hand |
| 10 | **App and integrations** | Jira and QMetry access | Live story fetch, push to QMetry | — | Not built. The Excel import is done by a person. |

> **Before building the QMetry push:** confirm the QMetry version and API (QTM4J or Cloud v8), the numeric IDs for priority and status, and how Testing Type is set on API import. Cases created through the API may be marked Automated.

### Lessons from Phase 0 worth building in

- Check stories against the real pages before writing; the old stories were for pages that do not exist.
- Keep test IDs stable (numbered by hand) so QMetry imports do not break when a case is removed.
- Use status/run labels (known-defect, needs-confirmation, blocked, not-repeatable, run-last) and enforce their notes with a check.
- Give every case that changes shared data cleanup steps, and make the runner verify the restore.
- Expect script-side false failures in the runner (timing, text with line breaks, colour names); recheck before reporting.

---

## 9. Open items

| Item | Status | What would close it |
|---|---|---|
| Partial save behaviour (AUR-204-TC17) | Needs confirmation | The team's answer. If they agree with the expected result, change the label to known-defect. If today's behaviour is intended, change the expected result. |
| Blocked cases: AUR-203-TC09, AUR-203-TC12, AUR-204-TC02 | Blocked | Dev data with a "frozen" zone row, a row in each days-of-cover group, or a quantity-0 row |
| Approve cases: AUR-205-TC03 to TC07 | Not run | Fresh recommendation data before each case, and confirmation that the test account has the approver role |
| Lockout case: AUR-201-TC29 | Not run | A run allowed to make 5 wrong tries (a 15-minute lock follows) |
| Labels and fields against the real QMetry project | Open | Access to QMetry; match the labels, categories, Module and Requirement ID, and the import column names |
| Space-only email (AUR-201-TC10) | New finding | The team decides: client-side "required", or send and refuse |
| Reason limit not enforced (AUR-204-TC15) | New finding | A fix, or a change to the 500-character decision |
| Locked-account message (AUR-201 AC4) | No case | An environment where an account can be locked and unlocked on request |
| Phase 1 agent, app and integrations | Not started | See section 8 |

### Open flags in the review reports (22)

| Story | Flags |
|---|---|
| AUR-201 | AC5 only partly covered · AC4 locked-account message has no case · Ending a session on purpose (TC25) · Failed-attempt count shared between cases |
| AUR-202 | Card titles shown in capitals · Refresh goes back to Plan window (TC04) · "DC: All DCs" not tested · Empty data looks like a load failure |
| AUR-203 | Data-dependent cases (TC09, TC12) · Frozen colour (TC09) · Unknown-cover rows in the distribution panel · 200-row limit |
| AUR-204 | Saved Reason cannot be checked on the page · Reason 501 characters (TC15) · Partial save expectation (TC17) · Row with REC QTY "—" (TC02) · Saves change shared test data |
| AUR-205 | Approver role for the test account · Fresh data for each approve case · Cards and distribution refresh (TC03) · Unsaved Override edits on Approve · Error text for the 0-quantity row (TC06) |

### Other loose ends

- `scripts/README.md` still lists the older case counts (30 for AUR-201, 16 for AUR-203); the current counts are 29 and 15.
- The AUR-201 story's open question 1 still says the too-long texts are "to confirm".

---

## 10. File index (package contents)

All paths are relative to the root of `TestCaseGen-Phase0-Deliverable.zip`.

### Report

| Path | What it holds |
|---|---|
| `testcase-gen-flow.md` | This report (Markdown) |
| `AgentFlow/testcase-gen-flow.html` | The same report as an interactive HTML page |

### Inputs

| Path | What it holds |
|---|---|
| `Agent-TestCase-Gen/agent-idea.md` (+ .html) | The agent plan and playbook |
| `Agent-TestCase-Gen/phase0/README.md` | What the Phase 0 data is (demo/synthetic) |
| `Agent-TestCase-Gen/phase0/jira-input/aurora-jira-stories-real.json` | The 5 stories used (AUR-201 to AUR-205) |
| `Agent-TestCase-Gen/phase0/jira-input/aurora-jira-stories.json` | The 6 old, outdated stories (AUR-101 to AUR-106) |
| `Agent-TestCase-Gen/phase0/jira-input/story-input.schema.json` | Cleaned story input schema |
| `Agent-TestCase-Gen/phase0/jira-input/jira-story-input-format.md` | Jira field → story input mapping |
| `Agent-TestCase-Gen/phase0/knowledge/previous_test_cases/` | 8 demo previous cases (.json, .xlsx), used for style |
| `Agent-TestCase-Gen/phase0/knowledge/ui_docs/README.md` | Proposed UI docs format |
| `testcase-gen-agent/context/README.md` | Guide to the UI context pack |
| `testcase-gen-agent/context/app-overview.md` | App purpose, sign-in, layout, menu, roles |
| `testcase-gen-agent/context/pages-index.md` | All 32 screens: menu, data source, access |
| `testcase-gen-agent/context/ui-patterns.md` | Shared behaviour: menu, loading, errors, formats, responsive |
| `testcase-gen-agent/context/pages/login.md` | Sign in page model, messages, assumptions |
| `testcase-gen-agent/context/pages/supply-protection.md` | Supply Protection page model, rules, messages, roles |
| `testcase-gen-agent/context/requirements-index.md` | Requirement docs vs built pages, safe ACs |
| `testcase-gen-agent/context/glossary.md` | Domain terms in plain English |
| `testcase-gen-agent/context/test-data.md` | Valid and invalid values per field |
| `testcase-gen-agent/context/screenshots/` | Dev screenshots and `SCREENSHOTS-TODO.md` |
| `qmerty-demo-settings/qmetry-demo-settings.json` / `.md` | Demo QMetry fields, priorities, labels, UDFs |
| `qmerty-demo-settings/qmetry-import-template.xlsx` | QMetry Excel import columns with one sample |
| `assumptions.md` | Round 3 decisions 1–4 with dates, reasons, affected cases |

### Generator scripts

| Path | What it holds |
|---|---|
| `testcase-gen-agent/scripts/README.md` | How to regenerate (build, --dry-run, --out) |
| `testcase-gen-agent/scripts/build.py` | Checks + export (JSON, review reports, Excel), team decisions |
| `testcase-gen-agent/scripts/common.py` | `tc()` builder, shared steps, banned vague words |
| `testcase-gen-agent/scripts/s201.py` … `s205.py` | Per story: ACs, page model, UI types, cases, flags, notes |

### Outputs: test cases

| Path | What it holds |
|---|---|
| `testcase-gen-agent/test-cases/AUR-20N-testcases.json` | Cases per story (QMetry fields) |
| `testcase-gen-agent/test-cases/AUR-20N-review.md` | Review report per story |
| `testcase-gen-agent/test-cases/aurora-testcases.xlsx` | All 83 cases in the QMetry import layout + Summary + How to use |

### Outputs: test results

| Path | What it holds |
|---|---|
| `testcase-gen-agent/test-results/results.xlsx` | Run result per case (+ Summary sheet) |
| `testcase-gen-agent/test-results/results-summary.md` | Run summary, failures, safety, data notes |
| `testcase-gen-agent/test-results/screenshots/` | 13 failure screenshots (emails blurred) |

### Not included

Meeting recordings, transcripts and meeting notes (`Meetings/`, `Basic-instructions/`, `imagerrors/`) are left out because they contain personal names. Python cache files are also left out.

---

*No credentials, tokens, real emails, internal URLs or app source code are included. TEST_USER, TEST_PASSWORD and AURORA_URL are placeholders.*
