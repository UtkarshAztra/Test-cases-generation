# AUR-202 review report

**Story:** Open Supply Protection and switch between Plan window and Flex window  
**Generated:** 2 Dec 2026 (Phase 0, Claude Code baseline)  
**Files:** `AUR-202-testcases.json`, rows in `aurora-testcases.xlsx`

## Summary

| Test cases | Steps | Est. minutes | ACs covered | Known-defect | Needs confirmation | Blocked | Not-repeatable | Run last | Open flags |
|---|---|---|---|---|---|---|---|---|---|
| 11 | 48 | 48 | 6 of 6 | 0 | 0 | 0 | 0 | 0 | 4 |

Priorities: Critical 1, High 3, Medium 7, Low 0.

Sources: the story (Jira JSON), `context/pages/*.md`, `context/test-data.md`, `context/ui-patterns.md`, screenshots, the playbook (agent-idea.md section 4) and the previous test cases (style only).

## Page model

```json
{
  "story": "AUR-202",
  "page": "Supply Protection",
  "path": "Left menu > Plan > Supply Protection (or Ctrl+K > Supply Protection); address AURORA_URL/supply",
  "fields": [],
  "actions": [
    {
      "name": "Vendor",
      "state": "selected, no effect"
    },
    {
      "name": "Distribution",
      "state": "disabled",
      "hover": "Internal transfers — coming soon"
    },
    {
      "name": "Plan window / Flex window",
      "default": "Plan window",
      "loading": [
        "Updating…",
        "Loading recommendations…"
      ]
    },
    {
      "name": "DC: All DCs",
      "state": "does nothing (DC filter not built)"
    }
  ],
  "other_elements": [
    "Summary cards (4 per window)",
    "Risk Alerts / Flex Alerts panel",
    "Days of Cover / Flex Outcome Distribution panel",
    "Planned Order Recommendations / Flex Recommendations table"
  ],
  "figma": []
}
```

## Acceptance criteria coverage

| AC | Criterion (short) | Cases |
|---|---|---|
| AC1 | Left menu > Plan > Supply Protection opens the page; top bar shows Plan and Supply Protection | TC01, TC02 |
| AC2 | Vendor selected; Distribution greyed out with hover "Internal transfers — coming soon" | TC03 |
| AC3 | Window switch with Plan window / Flex window; Plan window selected on open | TC01, TC04, TC10 |
| AC4 | Switching reloads cards, alerts, distribution and table; "Updating…" and "Loading recommendations…" | TC05, TC06, TC09, TC10, TC11 |
| AC5 | Plan window cards: Revenue at Risk, SKUs at Risk, Service Level, Plan Orders | TC01, TC06, TC07 |
| AC6 | Flex window cards: Revenue at Risk, Flex Triggers, Auto-applied, Escalations | TC05, TC08 |

## UI test type coverage

Only the playbook's UI types (section 4.1) are checked.

| UI test type | Applies? | Why | Cases |
|---|---|---|---|
| Smoke | Yes | Always | TC01 |
| Functional (UI behaviour) | Yes | Window switch (AC3, AC4) | TC04, TC05, TC06, TC09, TC11 |
| Form validation | No | No input fields in this story | — |
| Negative input | No | No input fields in this story | — |
| Boundary value | No | No limits in this story | — |
| Equivalence partitioning | No | No ranges or input groups in this story | — |
| UI flow | Yes | Reaching the page from the menu and from the command bar (AC1) | TC02 |
| UI states and messages | Yes | Disabled Distribution with hover text, loading texts, selected window | TC03, TC04, TC05, TC07, TC08, TC09 |
| Visual / layout | No | No Figma given; layout parts are checked in the smoke case | — |
| Accessibility | Yes | Always (at least one case per page) | TC10 |
| Responsive | No | No screen sizes for this page in the story; table scrolling is covered in AUR-203 | — |
| Cross-browser | No | No supported-browser list | — |
| Display formats / localization | No | Team decision 9: amounts and formats are not checked | — |

Usability (type 14) is a checklist item and is not flagged.

## Test cases

| ID | Summary | Priority | Category | Labels | Covers | Est. min |
|---|---|---|---|---|---|---|
| AUR-202-TC01 | Open Supply Protection from the left menu | Critical | Smoke | supply-protection, smoke, positive | AC1, AC3, AC5 | 6 |
| AUR-202-TC02 | Open Supply Protection from the Search box (Ctrl+K) | Medium | Functional | supply-protection, flow, positive | AC1 | 3 |
| AUR-202-TC03 | Vendor is selected and Distribution is greyed out with a hover text | Medium | Functional | supply-protection, ui-state | AC2 | 4 |
| AUR-202-TC04 | Plan window is selected when the page opens | High | Functional | supply-protection, functional, positive | AC3 | 4 |
| AUR-202-TC05 | Switching to Flex window reloads cards, panels and table for the Flex window | High | Functional | supply-protection, functional, positive | AC4, AC6 | 7 |
| AUR-202-TC06 | Switching back to Plan window shows the Plan cards, panels and table | High | Functional | supply-protection, functional, positive | AC4, AC5 | 6 |
| AUR-202-TC07 | Plan window cards show their sub-texts | Medium | Functional | supply-protection, ui-state | AC5 | 2 |
| AUR-202-TC08 | Flex window cards show their sub-texts | Medium | Functional | supply-protection, ui-state | AC6 | 3 |
| AUR-202-TC09 | Switching window throws away unsaved edits without a warning | Medium | Functional | supply-protection, functional, negative | AC4 | 6 |
| AUR-202-TC10 | Switch windows using only the keyboard | Medium | Accessibility | supply-protection, accessibility | AC3, AC4 | 4 |
| AUR-202-TC11 | Fast switching ends on the last window clicked | Medium | Functional | supply-protection, functional | AC4 | 3 |

## Team decisions applied

- Decision 4: Unsaved edits are lost with no warning on window switch, page leave or refresh (intended).
- Decision 9: Functionality, not numbers: amounts are only checked as shown.

## Review rounds

- Round 1: the smoke case also checked the card titles in normal case; changed every card check to name the on-screen capitals as seen in the screenshots.
- Round 1: added TC11 (fast switching) for the window switch, the only real action in the story.
- Round 2: no new findings. All cases pass the automated quality checks.

**Final automated quality check** (AC coverage, one goal and description parts, no vague words, every step has an expected outcome, page label first, known-defect / not-repeatable / run-last labels match their notes, no real credentials, Status New, Owner empty): all passed.

## Open flags (for a person to decide)

| # | Flag | Detail | Suggested action |
|---|---|---|---|
| 1 | Card titles shown in capitals | The screen shows the card titles in capital letters ("SKUS AT RISK"), the story writes them in normal case ("SKUs at Risk"). Cases name both. This is display styling, not a defect. | None; information only. |
| 2 | Refresh goes back to Plan window (TC04) | AUR-202 open question 2 (is not remembering the window intended?) is still open. TC04 expects the documented behaviour (back to Plan window). | Team to confirm; update TC04 if the window should be remembered. |
| 3 | "DC: All DCs" not tested | AUR-202 open question 3 is open: the button looks like a drop-down but does nothing. No case was written for it. | Team to decide whether a case should check that it does nothing. |
| 4 | Empty data looks like a load failure | AUR-202 open question 4 / SP A1: cases assume both windows have rows. An empty page can also mean the data failed to load with no error. | Team to confirm the test environment data before the run. |

## Not written (out of scope or excluded)

- Roles other than TEST_USER's (Viewer, no role): other accounts are out of scope for this run.
- Exact card values and amount formats (team decision 9).
