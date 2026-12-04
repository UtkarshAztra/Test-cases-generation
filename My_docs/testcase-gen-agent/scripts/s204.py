from common import tc, SP_PRE_EDIT, OPEN_SP, TO_FLEX, TO_PLAN, SAVE_OK, REFRESH, pick_row

KEY = "AUR-204"
D = "—"
PRE = SP_PRE_EDIT
REPEAT = "Cleanup steps put the original values back, so the case can be repeated."


def c(n, *a, **k):
    return tc(f"{KEY}-TC{n:02d}", *a, req=KEY, **k)


def set_ov(row, value, save_text):
    return (f"Click in row {row}'s OVERRIDE box, select the whole number (Ctrl+A) and type the new value.", value,
            f"The box shows {value}. {save_text}")


def restore(row, extra=""):
    return [(f"Cleanup: click in row {row}'s OVERRIDE box, select the number (Ctrl+A) and type the value written down at the start.{extra}",
             "The original Override value", "The box shows the original value."),
            ("Cleanup: if the button above the table reads \"Save (1)\", click it.", "",
             "The button reads \"Save\" and is greyed out. No red error box is shown.")]


CASES = [
    c(1, "Changing an Override raises the Save count; changing it back lowers it", "High",
      ["supply-protection", "functional", "positive"], "Functional",
      "an Override change marks the row as changed and is counted in \"Save (N)\", and changing it back removes it from the count.",
      PRE, ["AC1", "AC4"], [],
      [OPEN_SP, pick_row("A"),
       set_ov("A", "150", "The button above the table changes from \"Save\" (greyed out) to \"Save (1)\". (If the noted value is 150, use 151.)"),
       ("Select the number in row A's OVERRIDE box and type the value written down in step 2.", "The original Override value",
        "The button reads \"Save\" again and is greyed out. A \"reason (optional)\" box is still shown under the Override box.")],
      notes="No data is saved by this case.", types=["Functional (UI behaviour)", "UI states and messages"]),

    c(2, "Plan window shows an Override box only when REC QTY is above 0", "Medium",
      ["supply-protection", "ui-state", "blocked"], "Functional",
      "in the Plan window, rows with no recommended quantity show \"—\" instead of an Override box.",
      PRE + " The Plan window has at least one row whose REC QTY shows \"—\" (recommendation of 0). BLOCKED: this case can run only when the dev data has a Plan window row with a recommendation of 0 (REC QTY shows \"—\"); dev may have none.", ["AC1"],
      ["SP A1 (data-dependent)", "SP table: REC QTY shows \"—\" when the recommendation is 0"],
      [OPEN_SP,
       ("Find a row whose REC QTY shows a number above 0 and look at its OVERRIDE column.", "", "The OVERRIDE column shows a number box."),
       (f"Find a row whose REC QTY shows \"{D}\" and look at its OVERRIDE column.", "",
        f"The OVERRIDE column shows \"{D}\" and no box; nothing can be typed there.")],
      notes="Blocked until dev has a row with REC QTY \"—\" (decision 3, 2 Dec 2026); see the review report.", types=["UI states and messages"]),

    c(3, "Flex window shows an Override box on every row", "Medium", ["supply-protection", "ui-state"], "Functional",
      "in the Flex window every row has an Override box.",
      PRE, ["AC1"], [],
      [OPEN_SP, TO_FLEX,
       ("Look at the OVERRIDE column from the first row to the last (scroll down the table).", "",
        "Every row shows a number box in the OVERRIDE column; no row shows \"—\".")],
      types=["UI states and messages"]),

    c(4, "Reason box appears after an Override change; a Reason alone is not counted", "High",
      ["supply-protection", "functional"], "Functional",
      "the \"reason (optional)\" box appears once Override is changed, and typing a Reason without a changed value does not raise the Save count.",
      PRE, ["AC2"], ["SP business rules 2 and 3"],
      [OPEN_SP, pick_row("A"),
       ("Look under row A's OVERRIDE box.", "", "No \"reason (optional)\" box is shown."),
       set_ov("A", "150", "A box with the grey placeholder \"reason (optional)\" appears under the Override box. The button reads \"Save (1)\". (If the noted value is 150, use 151.)"),
       ("Select the number in row A's OVERRIDE box and type the value written down in step 2.", "The original Override value",
        "The button reads \"Save\" and is greyed out. The \"reason (optional)\" box is still shown."),
       ("Click in the \"reason (optional)\" box and type a reason.", "Vendor confirmed extra capacity",
        "The text is shown in the box. The button still reads \"Save\" and is greyed out."),
       REFRESH],
      notes="No data is saved by this case.", types=["Functional (UI behaviour)", "UI states and messages"]),

    c(5, "Save an Override with a Reason; the Override is kept after reload", "Critical",
      ["supply-protection", "functional", "positive"], "Functional",
      "a changed Override and its Reason are saved together, and the Override is still shown after a browser refresh.",
      PRE, ["AC1", "AC2", "AC4"], ["The saved Reason is not shown anywhere on the page after a reload (see the review report)"],
      [OPEN_SP, pick_row("A"),
       set_ov("A", "150", "The button reads \"Save (1)\" and the \"reason (optional)\" box appears. (If the noted value is 150, use 151.)"),
       ("Type a reason in the \"reason (optional)\" box under row A.", "Vendor confirmed extra capacity", "The reason is shown in the box."),
       ("Click \"Save (1)\".", "", SAVE_OK),
       REFRESH,
       ("Find row A (by its SKU name) and look at its OVERRIDE box.", "", "The box shows 150 (or 151). The button reads \"Save\" (greyed out).")]
      + restore("A"),
      notes=REPEAT, types=["Functional (UI behaviour)"]),

    c(6, "Ticking IGNORE fades the row and removes it from alerts and badges; unticking restores it", "High",
      ["supply-protection", "functional"], "Functional",
      "an unsaved Ignore tick fades the row, raises the Save count and removes the row from the alerts panel and the critical/warning badges; unticking puts everything back.",
      PRE + " The first item in the \"Risk Alerts\" panel is also a row in the table.", ["AC3"], [],
      [OPEN_SP,
       ("Write down the SKU name of the first item in the \"Risk Alerts\" panel and the numbers in the \"N critical\" and \"N warning\" badges next to the table title.", "",
        "The SKU name and both numbers are noted."),
       ("Find that SKU in the table and tick its IGNORE box.", "",
        "The row is shown faded. The button reads \"Save (1)\". A \"reason (optional)\" box appears under the row's Override."),
       ("Look at the \"Risk Alerts\" panel and the badges.", "",
        "The SKU noted in step 2 is no longer in the panel. One of the two badges (critical if the row's DAYS COVER was red, warning if amber) shows one less than noted."),
       ("Untick the same IGNORE box.", "",
        "The row is no longer faded. The button reads \"Save\" (greyed out). The SKU is back in the \"Risk Alerts\" panel and both badges show the numbers noted in step 2.")],
      notes="No data is saved by this case.", types=["Functional (UI behaviour)", "UI states and messages"]),

    c(7, "Saved Ignore is kept after reload and the row moves to the bottom", "High",
      ["supply-protection", "functional", "positive"], "Functional",
      "a saved Ignore stays ticked after a refresh, the row stays faded and it is listed at the bottom of the table.",
      PRE, ["AC3", "AC4"], [],
      [OPEN_SP,
       ("Find the first row in the table whose IGNORE box is not ticked. Write down its SKU name (row A).", "", "Row A is noted."),
       ("Tick row A's IGNORE box.", "", "Row A is shown faded and the button reads \"Save (1)\"."),
       ("Click \"Save (1)\".", "", SAVE_OK),
       REFRESH,
       ("Find row A in the table.", "",
        "Row A is shown faded with its IGNORE box ticked. It is below every row that is not ignored (at the bottom of the table, among the other faded rows)."),
       ("Cleanup: untick row A's IGNORE box and click \"Save (1)\".", "",
        "The button reads \"Save\" and is greyed out. Row A is no longer faded.")],
      notes=REPEAT, types=["Functional (UI behaviour)"]),

    c(8, "Save button: greyed out with no changes, counts changed rows, shows \"Saving…\"", "Medium",
      ["supply-protection", "ui-state"], "Functional",
      "the Save button label and state follow the number of changed rows, and buttons are blocked while saving.",
      PRE, ["AC4"], ["The busy state can be very short; the browser's network throttling is used to slow it down"],
      [OPEN_SP,
       ("Look at the button above the table on the right.", "", "It reads \"Save\" (no number) and is greyed out."),
       ("Click \"Save\".", "", "Nothing happens; no error appears and the table does not reload."),
       pick_row("A"),
       ("In row A, change the OVERRIDE box to a new value and also tick its IGNORE box.", "Override: 150 (or 151 if the box shows 150)",
        "The button reads \"Save (1)\": one row is counted once, even with two changes."),
       ("In the next row with a number box (row B), write down its Override value and change it.", "Override: 150 (or 151)",
        "The button reads \"Save (2)\"."),
       ("Press F12, open the Network tab and set throttling to \"Slow 3G\". Then click \"Save (2)\" and look at the page straight away.", "Slow 3G",
        "The button shows \"Saving…\" and is greyed out. The Approve button shows \"Working…\" and is greyed out. The IGNORE boxes are greyed out."),
       ("Wait until the table has reloaded. Set throttling back to \"No throttling\" and close the developer tools.", "", SAVE_OK),
       ("Cleanup: untick row A's IGNORE box, put back the Override values written down for rows A and B, then click the Save button.",
        "The original Override values", "The button reads \"Save\" and is greyed out. No red error box is shown.")],
      notes=REPEAT, types=["UI states and messages"]),

    c(9, "Save several changed rows at once and keep them after reload", "Critical",
      ["supply-protection", "functional", "positive"], "Functional",
      "one click on Save saves all changed rows (two Override changes and one Ignore) and they are kept after a refresh.",
      PRE, ["AC4"], [],
      [OPEN_SP,
       ("Write down the SKU names and Override values of the first three rows that show a number box and are not ignored (rows A, B and C).", "",
        "Three rows are noted."),
       ("Change row A's Override and row B's Override.", "Row A: 150 (or 151)\nRow B: 99999",
        "The boxes show the new values. The button reads \"Save (2)\"."),
       ("Tick row C's IGNORE box.", "", "Row C is faded. The button reads \"Save (3)\"."),
       ("Click \"Save (3)\".", "", SAVE_OK),
       REFRESH,
       ("Find rows A, B and C.", "",
        "Row A's Override shows 150 (or 151), row B's shows 99999, and row C is faded with IGNORE ticked at the bottom of the table."),
       ("Cleanup: put back the noted Override values for rows A and B, untick row C's IGNORE box, then click \"Save (3)\".",
        "The original Override values", "The button reads \"Save\" and is greyed out. No red error box is shown.")],
      notes=REPEAT, types=["Functional (UI behaviour)", "Equivalence partitioning"]),

    c(10, "Override of 0 is accepted and saved", "Medium", ["supply-protection", "boundary", "positive"], "Functional",
      "the lowest allowed Override, 0, can be saved.",
      PRE, ["AC1", "AC4"], ["The Flex window is used so that a saved 0 does not affect Approve in the Plan window (team decision 8)"],
      [OPEN_SP, TO_FLEX, pick_row("A", "Flex"),
       set_ov("A", "0", "The button reads \"Save (1)\". (If the noted value is 0, use 1 and check that it saves.)"),
       ("Click \"Save (1)\".", "", SAVE_OK),
       ("Look at row A's OVERRIDE box.", "", "It shows 0.")] + restore("A"),
      notes=REPEAT, types=["Boundary value"]),

    c(11, "Override of -1 is refused on Save and the edit stays on screen", "Medium",
      ["supply-protection", "boundary", "negative"], "Functional",
      "a value just below the minimum is refused when saving, and the unsaved value is kept so it can be corrected.",
      PRE, ["AC1", "AC4"], ["SP A10: no error is shown before Save"],
      [OPEN_SP, pick_row("A"),
       ("Click in row A's OVERRIDE box, select the number, type 0, then press the Down arrow key once.", "0, then Down arrow",
        "The box shows -1. The button reads \"Save (1)\"."),
       ("Click \"Save (1)\".", "",
        "A red box under the control bar shows \"Failed to save 1 of 1 change: \" followed by row A's SKU name. Row A's box still shows -1 and the button still reads \"Save (1)\"."),
       REFRESH,
       ("Find row A.", "", "Row A's Override shows the value written down in step 2. The red box is gone.")],
      notes="Nothing is saved by this case.", types=["Boundary value", "Negative input", "Form validation", "UI states and messages"]),

    c(12, "Typing a minus sign first does not give a negative Override", "Medium", ["supply-protection", "negative"], "Functional",
      "a lone \"-\" cannot stay in the box; typing \"-\" then 5 gives 5 (or 05), not -5.",
      PRE, ["AC1"], ["SP Override rules"],
      [OPEN_SP, pick_row("A"),
       ("Click in row A's OVERRIDE box, select the number and type a minus sign.", "-", "The box shows 0."),
       ("Type the digit 5.", "5", "The box shows 5 or 05. It does not show -5."),
       REFRESH],
      notes="Nothing is saved by this case.", types=["Negative input"]),

    c(13, "Decimal, empty and text values in Override", "Medium", ["supply-protection", "negative"], "Functional",
      "a pasted decimal is cut to a whole number, an empty box becomes 0, and letters cannot be entered.",
      PRE, ["AC1"], ["SP Override rules"],
      [OPEN_SP, pick_row("A"),
       ("Copy the value from Input Data, click in row A's OVERRIDE box, select the number and paste (Ctrl+V).", "10.7",
        "The box shows 10."),
       ("Select the number in the box and press Delete.", "", "The box shows 0."),
       ("Select the number in the box and type letters.", "abc", "The letters do not appear; the box shows a number (0)."),
       REFRESH],
      notes="Nothing is saved by this case.", types=["Negative input", "Equivalence partitioning"]),

    c(14, "Reason of 500 characters is accepted and saved", "Medium", ["supply-protection", "boundary", "positive"], "Functional",
      "a Reason at the 500-character limit can be typed in full and saved with an Override change.",
      PRE, ["AC2"], ["Team decision 6: Reason limit is 500 characters (SP A5 says no limit is enforced today)"],
      [OPEN_SP, pick_row("A"),
       set_ov("A", "150", "The button reads \"Save (1)\" and the \"reason (optional)\" box appears. (If the noted value is 150, use 151.)"),
       ("Paste the 500-character text in the \"reason (optional)\" box.", "The letter \"R\" 500 times",
        "The box holds all 500 characters (the text ends with an \"R\" after scrolling to its end)."),
       ("Click \"Save (1)\".", "", SAVE_OK)] + restore("A"),
      notes=REPEAT, types=["Boundary value"]),

    c(15, "Reason of 501 characters is blocked or refused", "Medium", ["supply-protection", "boundary", "negative"], "Functional",
      "a Reason one character over the 500-character limit cannot be saved.",
      PRE, ["AC2"], ["Team decision 6: Reason limit is 500 characters; how the 501st character is refused is not confirmed"],
      [OPEN_SP, pick_row("A"),
       set_ov("A", "150", "The button reads \"Save (1)\" and the \"reason (optional)\" box appears. (If the noted value is 150, use 151.)"),
       ("Paste the 501-character text in the \"reason (optional)\" box.", "The letter \"R\" 501 times",
        "Either the box keeps only 500 characters (the 501st is not added), or the box holds 501 characters."),
       ("Click \"Save (1)\".", "",
        "If the box held 500 characters: the save behaves as in AUR-204-TC14. If it held 501: a red box under the control bar shows a save error "
        "naming row A, and row A stays counted in \"Save (1)\". In neither case is a 501-character Reason saved."),
       REFRESH] + restore("A"),
      notes="Likely to fail today, because no Reason limit is enforced (SP A5). " + REPEAT, types=["Boundary value", "Negative input", "Form validation"]),

    c(16, "Reason with special characters is saved as plain text", "Medium", ["supply-protection", "positive"], "Functional",
      "a Reason with symbols and angle brackets is accepted and shown as typed.",
      PRE, ["AC2"], [],
      [OPEN_SP, pick_row("A"),
       set_ov("A", "150", "The button reads \"Save (1)\" and the \"reason (optional)\" box appears. (If the noted value is 150, use 151.)"),
       ("Type the reason in the \"reason (optional)\" box.", "Promo week — +20% & \"rush\" <test>",
        "The box shows exactly the text typed, including the angle brackets. No formatting is applied."),
       ("Click \"Save (1)\".", "", SAVE_OK)] + restore("A"),
      notes=REPEAT, types=["Equivalence partitioning"]),

    c(17, "Some rows save and one fails: saved rows are kept and the failed edit stays on screen", "High",
      ["supply-protection", "functional", "negative", "needs-confirmation"], "Functional",
      "when one row of a Save fails, the other rows are saved and kept, the red error stays, and the failed row keeps its edit.",
      PRE, ["AC4"], ["SP A12: today the error disappears and the failed row loses its edit",
                     "Decision 4 (2 Dec 2026): the expected result is kept, but the team has not answered yet"],
      [OPEN_SP, pick_row("A"),
       set_ov("A", "150", "The button reads \"Save (1)\". (If the noted value is 150, use 151.)"),
       ("Find the next row with a number box (row B). Write down its SKU name and Override value. Click in its box, select the number, type 0 and press the Down arrow key once.",
        "0, then Down arrow", "Row B's box shows -1. The button reads \"Save (2)\"."),
       ("Click \"Save (2)\". Wait 5 seconds.", "",
        "A red box under the control bar shows \"Failed to save 1 of 2 changes: \" followed by row B's SKU name, and it is still shown after 5 seconds. "
        "Row B's box still shows -1 and the button reads \"Save (1)\"."),
       REFRESH,
       ("Find row A.", "", "Row A's Override shows 150 (or 151): its change was saved.")] + restore("A"),
      notes=("NEEDS CONFIRMATION: the team has not answered yet. Today the reload clears the red error almost at once and row B loses its edit, "
             "so this case will fail; a failure here is not a confirmed defect until the team answers. " + REPEAT),
      types=["Functional (UI behaviour)", "UI states and messages"]),

    c(18, "Leaving the page throws away unsaved edits without a warning", "Medium",
      ["supply-protection", "functional", "negative"], "Functional",
      "unsaved edits are lost when the user opens another page, and no warning is shown (intended, team decision 4).",
      PRE, ["AC4"], ["SP A7 / team decision 4"],
      [OPEN_SP, pick_row("A"),
       set_ov("A", "150", "The button reads \"Save (1)\". (If the noted value is 150, use 151.)"),
       ("In the left menu, click \"Home\".", "", "No warning or pop-up appears. The Home page opens."),
       ("In the left menu, under the Plan group, click \"Supply Protection\" and find row A.", "",
        "Row A's Override shows the value written down in step 2. The button reads \"Save\" (greyed out).")],
      notes="Nothing is saved by this case.", types=["Functional (UI behaviour)", "UI states and messages"]),

    c(19, "Refreshing the browser throws away unsaved edits without a warning", "Medium",
      ["supply-protection", "functional", "negative"], "Functional",
      "unsaved edits are lost on a browser refresh, and no warning is shown (intended, team decision 4).",
      PRE, ["AC4"], ["SP A7 / team decision 4"],
      [OPEN_SP, pick_row("A"),
       ("Tick row A's IGNORE box.", "", "Row A is faded and the button reads \"Save (1)\"."),
       ("Refresh the browser (press F5).", "", "No \"Leave site?\" or other warning appears. The page reloads."),
       ("Find row A.", "", "Row A is not faded and its IGNORE box is not ticked. The button reads \"Save\" (greyed out).")],
      notes="Nothing is saved by this case.", types=["Functional (UI behaviour)", "UI states and messages"]),

    c(20, "Clicking Save twice quickly saves the changes once without an error", "Medium",
      ["supply-protection", "functional"], "Functional",
      "a double click on Save does not cause an error or a second save.",
      PRE, ["AC4"], ["The button is greyed out while saving (SP business rule 12)"],
      [OPEN_SP, pick_row("A"),
       set_ov("A", "150", "The button reads \"Save (1)\". (If the noted value is 150, use 151.)"),
       ("Double-click \"Save (1)\".", "", SAVE_OK),
       REFRESH,
       ("Find row A.", "", "Row A's Override shows 150 (or 151). No red error box is shown.")] + restore("A"),
      notes=REPEAT, types=["Functional (UI behaviour)"]),

    c(21, "Edit, ignore and save using only the keyboard", "Medium", ["supply-protection", "accessibility"], "Accessibility",
      "Override, Reason, Ignore and Save can all be used with the keyboard, with a visible focus outline.",
      PRE, ["AC1", "AC2", "AC3", "AC4"], [],
      [OPEN_SP, pick_row("A"),
       ("Click once in row A's OVERRIDE box. Using the keyboard only, select the number (Ctrl+A) and type the new value.", "150 (or 151)",
        "A focus outline is on the box. The button reads \"Save (1)\" and the \"reason (optional)\" box appears."),
       ("Press Tab.", "", "Focus moves to the \"reason (optional)\" box (focus outline visible)."),
       ("Type a reason, then press Tab until row A's IGNORE box has the focus, and press Space.", "Keyboard test",
        "A focus outline was visible on the IGNORE box. It is now ticked and the row is faded. The button still reads \"Save (1)\"."),
       ("Press Space again to untick it. Then press Shift+Tab / Tab until the \"Save (1)\" button has the focus, and press Enter.", "",
        "A focus outline was visible on the button. " + SAVE_OK)] + restore("A"),
      notes=REPEAT, types=["Accessibility"]),
]

ACS = {
    "AC1": "Override box (Plan: only when REC QTY > 0; Flex: always); change raises Save count; change back removes it",
    "AC2": "\"reason (optional)\" box appears after a change; Reason saved with the change; Reason alone not counted",
    "AC3": "Ignore tick fades the row, raises the count, leaves alerts and badges; untick restores",
    "AC4": "\"Save (N)\" / greyed \"Save\"; saves all at once with \"Saving…\"; kept after reload; ignored rows to the bottom",
}

PAGE_MODEL = {
    "story": KEY, "page": "Supply Protection (recommendations table)", "path": "Left menu > Plan > Supply Protection",
    "fields": [
        {"name": "Override", "type": "number", "required": False, "min": 0, "max": None, "whole_number": True,
         "rules": "decimals cut; empty or text becomes 0; negative refused on Save; Plan: shown only when REC QTY > 0",
         "error": "Failed to save X of Y change(s): <SKU names>"},
        {"name": "Reason", "type": "text", "required": False, "max_length": 500, "placeholder": "reason (optional)",
         "rules": "shown after Override or Ignore is changed; saved only with a changed Override or Ignore"},
        {"name": "Ignore", "type": "checkbox", "rules": "fades the row; greyed out while Save or Approve runs"}],
    "actions": [{"name": "Save (N)", "disabled_until": "at least one changed row", "busy": "Saving…", "success": "no message; table reloads"}],
    "other_elements": ["Red error box under the control bar"],
    "figma": [],
}

UI_TYPES = [
    ("Smoke", True, "Covered by AUR-202-TC01 (page opens with the table and Save button); not repeated here"),
    ("Functional (UI behaviour)", True, "Override, Ignore and Save actions (AC1–AC4)"),
    ("Form validation", True, "Override must be a whole number of 0 or more; Reason limit 500 (team decision 6)"),
    ("Negative input", True, "Override: negative, minus sign, decimal, empty, text"),
    ("Boundary value", True, "Override 0 / -1 (no maximum, team decision 6); Reason 500 / 501"),
    ("Equivalence partitioning", True, "Override typical (150) and large (99999); Reason special characters"),
    ("UI flow", False, "One page; leaving the page is covered as a state case (TC18)"),
    ("UI states and messages", True, "Save button states, \"Saving…\", faded rows, red save error, no unsaved-changes warning"),
    ("Visual / layout", False, "No Figma given"),
    ("Accessibility", True, "Always (at least one case per page)"),
    ("Responsive", False, "Covered for the page in AUR-203-TC16"),
    ("Cross-browser", False, "No supported-browser list"),
    ("Display formats / localization", False, "No formats in this story"),
]

FLAGS = [
    ("Saved Reason cannot be checked on the page", "AC2 and AC4 say the Reason is saved and kept, but after a reload the page does not show the "
     "saved Reason anywhere (the box appears only after a new change). TC05, TC14 and TC16 can only check that the save succeeds. "
     "The activity feed (SP rule 13) shows demo messages, so it cannot be used either.",
     "Team to confirm where a tester can see a saved Reason."),
    ("Reason 501 characters (TC15)", "Team decision 6 sets a 500-character limit, but SP A5 says no limit is enforced today, so TC15 will "
     "probably fail. The exact way of refusing (box stops at 500, or an error on Save) and the message are not confirmed.",
     "Team to confirm the intended behaviour and message."),
    ("Partial save failure expectation (TC17, needs-confirmation)", "No team answer yet (decision 4, 2 Dec 2026). TC17 expects: valid rows are saved "
     "and kept, the failed row keeps its value and the red error stays. Today the error disappears and the failed row loses its edit, so TC17 fails; "
     "this is not a confirmed defect until the team answers.",
     "Team to confirm the intended behaviour; then relabel TC17 known-defect or change its expected result."),
    ("Row with REC QTY \"—\" (TC02, blocked)", "Needs a Plan row with a recommendation of 0; dev data seen on 30 Nov 2026 may not have one. Labelled blocked (decision 3).",
     "Team to confirm the test data."),
    ("Saves change shared test data", "Cases TC05, TC07–TC10, TC14–TC17, TC20 and TC21 save changes and then put the original values back. "
     "A saved Override equal to the original value still counts as an override record.", "Accept, or reset data between runs."),
]

SKIPPED = [
    "Viewer / Planner accounts failing to save (other roles are out of scope).",
    "Override maximum boundary (team decision 6: no maximum).",
    "Saving more than about 100 rows at once (SP A14): rate limiting / performance, not UI testing.",
    "Activity feed entry for a saved Override (SP rule 13): outside this page; feed shows demo data.",
    "Success messages after Save (team decision 7: none exist).",
]

REVIEW_NOTES = [
    "Round 1: added cleanup steps to every case that saves, so cases can be repeated on the same data.",
    "Update 2 Dec 2026 (decision 3): TC02 labelled blocked; it can run only when dev has a row with a recommendation of 0.",
    "Update 2 Dec 2026 (decision 4): TC17 changed from known-defect to needs-confirmation; the expected result is unchanged.",
    "Round 1: moved the Override 0 case (TC10) to the Flex window, so a saved 0 cannot break Approve in the Plan window (team decision 8).",
    "Round 1: added TC20 (double click on Save) from the playbook's Save button pattern.",
    "Round 2: \"Form validation\" applied but no case was tagged with it; tagged TC11 (negative Override refused on Save) and TC15 (Reason limit).",
    "Round 2: TC15's expected outcome named two possible results; kept both because team decision 6 says \"rejected or blocked\", and flagged it.",
]
