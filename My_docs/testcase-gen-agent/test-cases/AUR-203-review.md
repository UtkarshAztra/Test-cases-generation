# AUR-203 review report

**Story:** Review at-risk SKUs in the alerts panel, distribution panel and recommendations table  
**Generated:** 2 Dec 2026 (Phase 0, Claude Code baseline)  
**Files:** `AUR-203-testcases.json`, rows in `aurora-testcases.xlsx`

## Summary

| Test cases | Steps | Est. minutes | ACs covered | Known-defect | Needs confirmation | Blocked | Not-repeatable | Run last | Open flags |
|---|---|---|---|---|---|---|---|---|---|
| 15 | 53 | 53 | 9 of 9 | 0 | 0 | 2 | 0 | 0 | 4 |

Priorities: Critical 0, High 7, Medium 7, Low 1.

Sources: the story (Jira JSON), `context/pages/*.md`, `context/test-data.md`, `context/ui-patterns.md`, screenshots, the playbook (agent-idea.md section 4) and the previous test cases (style only).

## Page model

```json
{
  "story": "AUR-203",
  "page": "Supply Protection",
  "path": "Left menu > Plan > Supply Protection",
  "fields": [],
  "actions": [
    {
      "name": "Plan window / Flex window",
      "default": "Plan window"
    }
  ],
  "other_elements": [
    "Alerts panel (max 6 items, \"N open\")",
    "Distribution panel (4 Plan groups / 3 Flex groups)",
    "Recommendations table (up to 200 rows, fixed order, no paging, search or sort)",
    "Badges \"N critical\" / \"N warning\"",
    "ZONE and DAYS COVER colour rules"
  ],
  "figma": []
}
```

## Acceptance criteria coverage

| AC | Criterion (short) | Cases |
|---|---|---|
| AC1 | Alerts panel: at most 6 items; Risk Alerts / Flex Alerts; "N open"; SKU name and vendor · DC; "No open alerts." | TC01, TC02, TC03 |
| AC2 | Days of Cover Distribution: 0-7d, 7-14d, 14-30d, 30+d with "N SKUs" and % | TC04 |
| AC3 | Flex Outcome Distribution: auto-applied, escalated, blocked | TC05 |
| AC4 | Planned Order Recommendations columns | TC06, TC16 |
| AC5 | Flex Recommendations columns | TC07 |
| AC6 | ZONE badge colours: liquid teal, slushy purple, others amber | TC08, TC09, TC15 |
| AC7 | DAYS COVER "Unknown" (grey, empty bar) | TC10, TC15 |
| AC8 | DAYS COVER colours and the "N critical" / "N warning" badges (ignored rows not counted) | TC12, TC13, TC15 |
| AC9 | Revenue at Risk card and REV AT RISK cells show amounts (or "—") | TC14 |

## UI test type coverage

Only the playbook's UI types (section 4.1) are checked.

| UI test type | Applies? | Why | Cases |
|---|---|---|---|
| Smoke | Yes | Covered by AUR-202-TC01 (page opens with panels and table); not repeated here | — |
| Functional (UI behaviour) | Yes | Panel and table content per window, badge counts (AC1–AC5, AC8) | TC01, TC02, TC04, TC05, TC06, TC07, TC13 |
| Form validation | No | No input fields in this story | — |
| Negative input | No | No input fields in this story | — |
| Boundary value | No | Decision 3 (2 Dec 2026): we test functionality, not numbers; the case checking exact days of cover 7, 8, 14 and 15 was removed | — |
| Equivalence partitioning | Yes | ZONE values and DAYS COVER groups (AC6, AC8) | TC08, TC09, TC12 |
| UI flow | No | One page; no movement between screens | — |
| UI states and messages | Yes | Empty alerts panel, "Unknown" cover, colour states | TC03, TC08, TC09, TC10, TC13, TC14 |
| Visual / layout | No | No Figma given; colours are checked in the state cases | — |
| Accessibility | Yes | Always (at least one case per page) | TC15 |
| Responsive | Yes | UI docs: the table scrolls sideways when it does not fit | TC16 |
| Cross-browser | No | No supported-browser list | — |
| Display formats / localization | No | Team decision 9: amount formats and values are not checked | — |

Usability (type 14) is a checklist item and is not flagged.

## Test cases

| ID | Summary | Priority | Category | Labels | Covers | Est. min |
|---|---|---|---|---|---|---|
| AUR-203-TC01 | Risk Alerts panel shows at most 6 items with SKU name and vendor · DC | High | Functional | supply-protection, functional, positive | AC1 | 4 |
| AUR-203-TC02 | Flex Alerts panel shows at most 6 items with SKU name and vendor · DC | High | Functional | supply-protection, functional, positive | AC1 | 4 |
| AUR-203-TC03 | Alerts panel says "No open alerts." when every row is ignored | Medium | Functional | supply-protection, ui-state | AC1 | 5 |
| AUR-203-TC04 | Days of Cover Distribution shows four groups with SKU counts and percentages | High | Functional | supply-protection, functional, positive | AC2 | 3 |
| AUR-203-TC05 | Flex Outcome Distribution shows auto-applied, escalated and blocked | High | Functional | supply-protection, functional, positive | AC3 | 4 |
| AUR-203-TC06 | Planned Order Recommendations table has the Plan window columns | High | Functional | supply-protection, functional, positive | AC4 | 3 |
| AUR-203-TC07 | Flex Recommendations table has the Flex window columns | High | Functional | supply-protection, functional, positive | AC5 | 3 |
| AUR-203-TC08 | ZONE shows liquid in teal and slushy in purple | Medium | Functional | supply-protection, ui-state | AC6 | 3 |
| AUR-203-TC09 | ZONE shows any other value, such as frozen, in amber | Medium | Functional | supply-protection, ui-state, blocked | AC6 | 2 |
| AUR-203-TC10 | DAYS COVER shows "Unknown" when a row has no value | Medium | Functional | supply-protection, ui-state | AC7 | 2 |
| AUR-203-TC12 | DAYS COVER colour for one value in each group | Medium | Functional | supply-protection, equivalence, blocked | AC8 | 4 |
| AUR-203-TC13 | Critical and warning badges leave out ignored rows | High | Functional | supply-protection, functional | AC8 | 4 |
| AUR-203-TC14 | Revenue at Risk card and REV AT RISK cells show amounts | Medium | Functional | supply-protection, ui-state | AC9 | 5 |
| AUR-203-TC15 | Risk is shown in text as well as colour | Medium | Accessibility | supply-protection, accessibility | AC6, AC7, AC8 | 3 |
| AUR-203-TC16 | Narrow window: the table scrolls sideways inside its card | Low | Functional | supply-protection, responsive, layout | AC4 | 4 |

## Team decisions applied

- Decision 9: Functionality, not numbers: amounts are only checked as shown.
- Decision 10: Home Supply Protection card is dummy data; no cases for its numbers.

## Review rounds

- Round 1: the AC1 empty state ("No open alerts.") had no case and depended on empty data. Added TC03, which uses unsaved Ignore ticks so it can be run on any data without saving.
- Round 1: split the DAYS COVER colour check into a boundary case (TC11) and an equivalence case (TC12).
- Update 2 Dec 2026 (decision 3): removed TC11 (exact days of cover 7, 8, 14, 15), because we test functionality, not numbers. TC09 (frozen zone) labelled blocked until dev has such a row.
- Update 3 Dec 2026 (decision 3): TC12 (one days-of-cover value per colour group) also labelled blocked, because dev may not have rows in each group.
- Round 2: no new findings. All cases pass the automated quality checks.

**Final automated quality check** (AC coverage, one goal and description parts, no vague words, every step has an expected outcome, page label first, known-defect / not-repeatable / run-last labels match their notes, no real credentials, Status New, Owner empty): all passed.

## Open flags (for a person to decide)

| # | Flag | Detail | Suggested action |
|---|---|---|---|
| 1 | Data-dependent cases (TC09, TC12) | Dev data seen on 30 Nov 2026 has mostly "0d" and "Unknown" rows and no "frozen" zone. TC09 needs a non-liquid/slushy zone and is labelled blocked (decision 3). TC12 needs one row per days-of-cover group and is also labelled blocked. AUR-203 open question 4 is still open. | Team to confirm or add test rows; otherwise mark these cases blocked. |
| 2 | Frozen colour (TC09) | AUR-203 open question 3: amber for "frozen" is not confirmed as intended. TC09 follows AC6 (amber). | Team to confirm. |
| 3 | Unknown-cover rows in the distribution panel | AUR-203 open question 1 is open (unknown rows are left out of the panel). No case checks this. | Team to confirm; add a case if a count of unknown rows is wanted. |
| 4 | 200-row limit | AUR-203 open question 2 is open. No case checks the 200-row limit, because the test data has fewer rows. | Team to confirm; add a case if a message is wanted. |

## Not written (out of scope or excluded)

- Exact amounts, rounding and formats on the card and REV AT RISK cells (team decision 9).
- Home page Supply Protection card numbers (team decision 10: dummy data).

## Run order notes

blocked = can run only when the needed data exists in dev.

- AUR-203-TC09 (blocked): ZONE shows any other value, such as frozen, in amber
- AUR-203-TC12 (blocked): DAYS COVER colour for one value in each group
