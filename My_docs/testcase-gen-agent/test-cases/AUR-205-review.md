# AUR-205 review report

**Story:** Approve all pending recommendations in one go  
**Generated:** 2 Dec 2026 (Phase 0, Claude Code baseline)  
**Files:** `AUR-205-testcases.json`, rows in `aurora-testcases.xlsx`

## Summary

| Test cases | Steps | Est. minutes | ACs covered | Known-defect | Needs confirmation | Blocked | Not-repeatable | Run last | Open flags |
|---|---|---|---|---|---|---|---|---|---|
| 7 | 36 | 41 | 2 of 2 | 1 | 0 | 0 | 5 | 0 | 5 |

Priorities: Critical 1, High 3, Medium 3, Low 0.

Sources: the story (Jira JSON), `context/pages/*.md`, `context/test-data.md`, `context/ui-patterns.md`, screenshots, the playbook (agent-idea.md section 4) and the previous test cases (style only).

## Page model

```json
{
  "story": "AUR-205",
  "page": "Supply Protection (control bar)",
  "path": "Left menu > Plan > Supply Protection",
  "fields": [],
  "actions": [
    {
      "name": "Approve (N)",
      "disabled_until": "at least one countable row",
      "busy": "Working…",
      "success": "no message; table reloads, approved rows drop out",
      "confirmation": "none"
    }
  ],
  "other_elements": [
    "Save (N) (Approve uses saved values only)",
    "Ignore checkboxes",
    "Red error box"
  ],
  "figma": []
}
```

## Acceptance criteria coverage

| AC | Criterion (short) | Cases |
|---|---|---|
| AC1 | "Approve (N)" counts not-approved, not-ignored rows (incl. unsaved ticks); Flex excludes blocked/escalated; greyed "Approve" when none; "Working…"; ignored rows not approved | TC01, TC02, TC03, TC04, TC05, TC06, TC07 |
| AC2 | After approval the page reloads; approved rows leave the table; cards and distribution panel refresh | TC03, TC04, TC06 |

## UI test type coverage

Only the playbook's UI types (section 4.1) are checked.

| UI test type | Applies? | Why | Cases |
|---|---|---|---|
| Smoke | Yes | Covered by AUR-202-TC01 (Approve button visible); not repeated here | — |
| Functional (UI behaviour) | Yes | Approve count and approval (AC1, AC2) | TC01, TC02, TC03, TC04, TC05, TC06 |
| Form validation | No | No input fields in this story | — |
| Negative input | Yes | Order quantity of 0 (team decision 8) | TC06 |
| Boundary value | No | No limits in this story | — |
| Equivalence partitioning | No | Row groups (ignored / blocked / escalated / countable) are covered by the functional cases | — |
| UI flow | No | One page | — |
| UI states and messages | Yes | Greyed "Approve", "Working…", red error | TC01, TC02, TC03, TC06 |
| Visual / layout | No | No Figma given | — |
| Accessibility | Yes | Always (at least one case per page) | TC07 |
| Responsive | No | Covered for the page in AUR-203-TC16 | — |
| Cross-browser | No | No supported-browser list | — |
| Display formats / localization | No | No formats in this story | — |

Usability (type 14) is a checklist item and is not flagged.

## Test cases

| ID | Summary | Priority | Category | Labels | Covers | Est. min |
|---|---|---|---|---|---|---|
| AUR-205-TC01 | Approve (N) counts rows that are not ignored, including unsaved Ignore ticks | High | Functional | supply-protection, functional | AC1 | 4 |
| AUR-205-TC02 | Flex window does not count blocked or escalated rows | Medium | Functional | supply-protection, functional, ui-state | AC1 | 5 |
| AUR-205-TC03 | Approve all pending rows in the Plan window | Critical | Functional | supply-protection, functional, positive, not-repeatable | AC1, AC2 | 12 |
| AUR-205-TC04 | Saved ignored rows are not approved and stay in the table | High | Functional | supply-protection, functional, not-repeatable | AC1, AC2 | 6 |
| AUR-205-TC05 | Unsaved Ignore tick keeps the row out of the approval | Medium | Functional | supply-protection, functional, not-repeatable | AC1 | 5 |
| AUR-205-TC06 | Order quantity of 0 on one row: the other rows are still approved | High | Functional | supply-protection, functional, negative, known-defect, not-repeatable | AC1, AC2 | 6 |
| AUR-205-TC07 | Approve all pending rows using only the keyboard | Medium | Accessibility | supply-protection, accessibility, not-repeatable | AC1 | 3 |

## Team decisions applied

- Decision 7: No success or confirmation messages after Save or Approve.
- Decision 8: Quantity 0 making Approve fail for all rows is a defect; expected: other rows approved (known-defect).
- Decision 9: Functionality, not numbers: amounts are only checked as shown.
- Decision 11: Approve cases: precondition "fresh recommendation data", labelled not-repeatable.

## Review rounds

- Round 1: TC01 and TC02 check the Approve count without clicking Approve, so they stay repeatable; only TC03–TC07 are labelled not-repeatable.
- Round 1: removed the planned case for unsaved Override edits on Approve: its result cannot be seen on screen after the row is approved. Moved to open flags.
- Round 2: "Negative input" applied but TC06 (order quantity 0) was not tagged with it; tagged. No other findings.

**Final automated quality check** (AC coverage, one goal and description parts, no vague words, every step has an expected outcome, page label first, known-defect / not-repeatable / run-last labels match their notes, no real credentials, Status New, Owner empty): all passed.

## Open flags (for a person to decide)

| # | Flag | Detail | Suggested action |
|---|---|---|---|
| 1 | Approver role for TEST_USER | SP A13 / AUR-205 open question 1: a user who can Save may still get "Role '…' required to approve". All approve cases assume TEST_USER can approve. | Team to confirm before running TC03–TC07. |
| 2 | Fresh data for each approve case | TC03–TC07 each need fresh recommendation data, because approving cannot be undone (AUR-205 open question 6). | Team to confirm how and how often dev data can be reset. |
| 3 | Cards and distribution refresh (TC03) | SP A11: cards and the distribution panel can lag for about 5 minutes. TC03 waits 5 minutes. Its last check assumes all open Plan rows fit in the table (200 rows or fewer). | Team to confirm the wait time. |
| 4 | Unsaved Override edits on Approve | AUR-205 open question 4: Approve does not save pending Override edits. No case checks this, because the approved row leaves the table and the saved value cannot be seen afterwards. | Team to decide whether a case is needed. |
| 5 | Error text for the 0-quantity row (TC06) | Team decision 8 sets the outcome (only that row fails), but not the message text. TC06 checks only that a red error names row A. | Team to confirm the intended message. |

## Not written (out of scope or excluded)

- Viewer / Planner accounts getting "Missing supply.protection.action permission" (other roles are out of scope).
- Concurrent approvals, deadlock and timeout messages, workflow registry errors: backend behaviour, not UI testing.
- Confirmation pop-up and success message (team decision 7: none exist).
- Approving single rows (not possible on the page).

## Known-defect cases

These cases expect the intended behaviour and will fail until the defect is fixed:

- AUR-205-TC06: Order quantity of 0 on one row: the other rows are still approved

## Run order notes

blocked = can run only when the needed data exists in dev.

- AUR-205-TC03 (not-repeatable): Approve all pending rows in the Plan window
- AUR-205-TC04 (not-repeatable): Saved ignored rows are not approved and stay in the table
- AUR-205-TC05 (not-repeatable): Unsaved Ignore tick keeps the row out of the approval
- AUR-205-TC06 (not-repeatable): Order quantity of 0 on one row: the other rows are still approved
- AUR-205-TC07 (not-repeatable): Approve all pending rows using only the keyboard
