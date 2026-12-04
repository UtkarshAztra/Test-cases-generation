# AUR-204 review report

**Story:** Change Override, Reason and Ignore on recommendations and save them  
**Generated:** 2 Dec 2026 (Phase 0, Claude Code baseline)  
**Files:** `AUR-204-testcases.json`, rows in `aurora-testcases.xlsx`

## Summary

| Test cases | Steps | Est. minutes | ACs covered | Known-defect | Needs confirmation | Blocked | Not-repeatable | Run last | Open flags |
|---|---|---|---|---|---|---|---|---|---|
| 21 | 137 | 137 | 4 of 4 | 0 | 1 | 1 | 0 | 0 | 5 |

Priorities: Critical 2, High 5, Medium 14, Low 0.

Sources: the story (Jira JSON), `context/pages/*.md`, `context/test-data.md`, `context/ui-patterns.md`, screenshots, the playbook (agent-idea.md section 4) and the previous test cases (style only).

## Page model

```json
{
  "story": "AUR-204",
  "page": "Supply Protection (recommendations table)",
  "path": "Left menu > Plan > Supply Protection",
  "fields": [
    {
      "name": "Override",
      "type": "number",
      "required": false,
      "min": 0,
      "max": null,
      "whole_number": true,
      "rules": "decimals cut; empty or text becomes 0; negative refused on Save; Plan: shown only when REC QTY > 0",
      "error": "Failed to save X of Y change(s): <SKU names>"
    },
    {
      "name": "Reason",
      "type": "text",
      "required": false,
      "max_length": 500,
      "placeholder": "reason (optional)",
      "rules": "shown after Override or Ignore is changed; saved only with a changed Override or Ignore"
    },
    {
      "name": "Ignore",
      "type": "checkbox",
      "rules": "fades the row; greyed out while Save or Approve runs"
    }
  ],
  "actions": [
    {
      "name": "Save (N)",
      "disabled_until": "at least one changed row",
      "busy": "Saving…",
      "success": "no message; table reloads"
    }
  ],
  "other_elements": [
    "Red error box under the control bar"
  ],
  "figma": []
}
```

## Acceptance criteria coverage

| AC | Criterion (short) | Cases |
|---|---|---|
| AC1 | Override box (Plan: only when REC QTY > 0; Flex: always); change raises Save count; change back removes it | TC01, TC02, TC03, TC05, TC10, TC11, TC12, TC13, TC21 |
| AC2 | "reason (optional)" box appears after a change; Reason saved with the change; Reason alone not counted | TC04, TC05, TC14, TC15, TC16, TC21 |
| AC3 | Ignore tick fades the row, raises the count, leaves alerts and badges; untick restores | TC06, TC07, TC21 |
| AC4 | "Save (N)" / greyed "Save"; saves all at once with "Saving…"; kept after reload; ignored rows to the bottom | TC01, TC05, TC07, TC08, TC09, TC10, TC11, TC17, TC18, TC19, TC20, TC21 |

## UI test type coverage

Only the playbook's UI types (section 4.1) are checked.

| UI test type | Applies? | Why | Cases |
|---|---|---|---|
| Smoke | Yes | Covered by AUR-202-TC01 (page opens with the table and Save button); not repeated here | — |
| Functional (UI behaviour) | Yes | Override, Ignore and Save actions (AC1–AC4) | TC01, TC04, TC05, TC06, TC07, TC09, TC17, TC18, TC19, TC20 |
| Form validation | Yes | Override must be a whole number of 0 or more; Reason limit 500 (team decision 6) | TC11, TC15 |
| Negative input | Yes | Override: negative, minus sign, decimal, empty, text | TC11, TC12, TC13, TC15 |
| Boundary value | Yes | Override 0 / -1 (no maximum, team decision 6); Reason 500 / 501 | TC10, TC11, TC14, TC15 |
| Equivalence partitioning | Yes | Override typical (150) and large (99999); Reason special characters | TC09, TC13, TC16 |
| UI flow | No | One page; leaving the page is covered as a state case (TC18) | — |
| UI states and messages | Yes | Save button states, "Saving…", faded rows, red save error, no unsaved-changes warning | TC01, TC02, TC03, TC04, TC06, TC08, TC11, TC17, TC18, TC19 |
| Visual / layout | No | No Figma given | — |
| Accessibility | Yes | Always (at least one case per page) | TC21 |
| Responsive | No | Covered for the page in AUR-203-TC16 | — |
| Cross-browser | No | No supported-browser list | — |
| Display formats / localization | No | No formats in this story | — |

Usability (type 14) is a checklist item and is not flagged.

## Test cases

| ID | Summary | Priority | Category | Labels | Covers | Est. min |
|---|---|---|---|---|---|---|
| AUR-204-TC01 | Changing an Override raises the Save count; changing it back lowers it | High | Functional | supply-protection, functional, positive | AC1, AC4 | 4 |
| AUR-204-TC02 | Plan window shows an Override box only when REC QTY is above 0 | Medium | Functional | supply-protection, ui-state, blocked | AC1 | 3 |
| AUR-204-TC03 | Flex window shows an Override box on every row | Medium | Functional | supply-protection, ui-state | AC1 | 3 |
| AUR-204-TC04 | Reason box appears after an Override change; a Reason alone is not counted | High | Functional | supply-protection, functional | AC2 | 7 |
| AUR-204-TC05 | Save an Override with a Reason; the Override is kept after reload | Critical | Functional | supply-protection, functional, positive | AC1, AC2, AC4 | 9 |
| AUR-204-TC06 | Ticking IGNORE fades the row and removes it from alerts and badges; unticking restores it | High | Functional | supply-protection, functional | AC3 | 5 |
| AUR-204-TC07 | Saved Ignore is kept after reload and the row moves to the bottom | High | Functional | supply-protection, functional, positive | AC3, AC4 | 7 |
| AUR-204-TC08 | Save button: greyed out with no changes, counts changed rows, shows "Saving…" | Medium | Functional | supply-protection, ui-state | AC4 | 9 |
| AUR-204-TC09 | Save several changed rows at once and keep them after reload | Critical | Functional | supply-protection, functional, positive | AC4 | 8 |
| AUR-204-TC10 | Override of 0 is accepted and saved | Medium | Functional | supply-protection, boundary, positive | AC1, AC4 | 8 |
| AUR-204-TC11 | Override of -1 is refused on Save and the edit stays on screen | Medium | Functional | supply-protection, boundary, negative | AC1, AC4 | 6 |
| AUR-204-TC12 | Typing a minus sign first does not give a negative Override | Medium | Functional | supply-protection, negative | AC1 | 5 |
| AUR-204-TC13 | Decimal, empty and text values in Override | Medium | Functional | supply-protection, negative | AC1 | 6 |
| AUR-204-TC14 | Reason of 500 characters is accepted and saved | Medium | Functional | supply-protection, boundary, positive | AC2 | 7 |
| AUR-204-TC15 | Reason of 501 characters is blocked or refused | Medium | Functional | supply-protection, boundary, negative | AC2 | 8 |
| AUR-204-TC16 | Reason with special characters is saved as plain text | Medium | Functional | supply-protection, positive | AC2 | 7 |
| AUR-204-TC17 | Some rows save and one fails: saved rows are kept and the failed edit stays on screen | High | Functional | supply-protection, functional, negative, needs-confirmation | AC4 | 9 |
| AUR-204-TC18 | Leaving the page throws away unsaved edits without a warning | Medium | Functional | supply-protection, functional, negative | AC4 | 5 |
| AUR-204-TC19 | Refreshing the browser throws away unsaved edits without a warning | Medium | Functional | supply-protection, functional, negative | AC4 | 5 |
| AUR-204-TC20 | Clicking Save twice quickly saves the changes once without an error | Medium | Functional | supply-protection, functional | AC4 | 8 |
| AUR-204-TC21 | Edit, ignore and save using only the keyboard | Medium | Accessibility | supply-protection, accessibility | AC1, AC2, AC3, AC4 | 8 |

## Team decisions applied

- Decision 4: Unsaved edits are lost with no warning on window switch, page leave or refresh (intended).
- Decision 5: Partial save failure: expected result is kept (valid rows saved, invalid row keeps its value, red error stays), but the team has not answered; labelled needs-confirmation (assumptions.md, decision 4, 2 Dec 2026).
- Decision 6: Override has no maximum (no maximum-boundary case); Reason limit is 500 characters.
- Decision 7: No success or confirmation messages after Save or Approve.

## Review rounds

- Round 1: added cleanup steps to every case that saves, so cases can be repeated on the same data.
- Update 2 Dec 2026 (decision 3): TC02 labelled blocked; it can run only when dev has a row with a recommendation of 0.
- Update 2 Dec 2026 (decision 4): TC17 changed from known-defect to needs-confirmation; the expected result is unchanged.
- Round 1: moved the Override 0 case (TC10) to the Flex window, so a saved 0 cannot break Approve in the Plan window (team decision 8).
- Round 1: added TC20 (double click on Save) from the playbook's Save button pattern.
- Round 2: "Form validation" applied but no case was tagged with it; tagged TC11 (negative Override refused on Save) and TC15 (Reason limit).
- Round 2: TC15's expected outcome named two possible results; kept both because team decision 6 says "rejected or blocked", and flagged it.

**Final automated quality check** (AC coverage, one goal and description parts, no vague words, every step has an expected outcome, page label first, known-defect / not-repeatable / run-last labels match their notes, no real credentials, Status New, Owner empty): all passed.

## Open flags (for a person to decide)

| # | Flag | Detail | Suggested action |
|---|---|---|---|
| 1 | Saved Reason cannot be checked on the page | AC2 and AC4 say the Reason is saved and kept, but after a reload the page does not show the saved Reason anywhere (the box appears only after a new change). TC05, TC14 and TC16 can only check that the save succeeds. The activity feed (SP rule 13) shows demo messages, so it cannot be used either. | Team to confirm where a tester can see a saved Reason. |
| 2 | Reason 501 characters (TC15) | Team decision 6 sets a 500-character limit, but SP A5 says no limit is enforced today, so TC15 will probably fail. The exact way of refusing (box stops at 500, or an error on Save) and the message are not confirmed. | Team to confirm the intended behaviour and message. |
| 3 | Partial save failure expectation (TC17, needs-confirmation) | No team answer yet (decision 4, 2 Dec 2026). TC17 expects: valid rows are saved and kept, the failed row keeps its value and the red error stays. Today the error disappears and the failed row loses its edit, so TC17 fails; this is not a confirmed defect until the team answers. | Team to confirm the intended behaviour; then relabel TC17 known-defect or change its expected result. |
| 4 | Row with REC QTY "—" (TC02, blocked) | Needs a Plan row with a recommendation of 0; dev data seen on 30 Nov 2026 may not have one. Labelled blocked (decision 3). | Team to confirm the test data. |
| 5 | Saves change shared test data | Cases TC05, TC07–TC10, TC14–TC17, TC20 and TC21 save changes and then put the original values back. A saved Override equal to the original value still counts as an override record. | Accept, or reset data between runs. |

## Not written (out of scope or excluded)

- Viewer / Planner accounts failing to save (other roles are out of scope).
- Override maximum boundary (team decision 6: no maximum).
- Saving more than about 100 rows at once (SP A14): rate limiting / performance, not UI testing.
- Activity feed entry for a saved Override (SP rule 13): outside this page; feed shows demo data.
- Success messages after Save (team decision 7: none exist).

## Needs-confirmation cases

The team has not confirmed the expected result. A failure here is not a confirmed defect until the team answers:

- AUR-204-TC17: Some rows save and one fails: saved rows are kept and the failed edit stays on screen

## Run order notes

blocked = can run only when the needed data exists in dev.

- AUR-204-TC02 (blocked): Plan window shows an Override box only when REC QTY is above 0
