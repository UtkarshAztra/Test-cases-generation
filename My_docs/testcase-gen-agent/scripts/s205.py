from common import tc, SP_PRE_EDIT, OPEN_SP, TO_FLEX, SAVE_OK, REFRESH

KEY = "AUR-205"
D = "—"
PRE = SP_PRE_EDIT
PRE_APPROVE = (PRE + " Fresh recommendation data has been loaded in the test environment just before this case "
               "(approving cannot be undone from the page). TEST_USER can approve (it has the approver role, SP A13). "
               "In the Plan window, every row counted by Approve has REC QTY above 0 and no saved Override of 0.")
NR = "Not repeatable: approving changes the data and cannot be undone from the page. Load fresh recommendation data before running it again."


def c(n, *a, **k):
    return tc(f"{KEY}-TC{n:02d}", *a, req=KEY, **k)


APPROVE_RELOAD = ("The button shows \"Working…\" and is greyed out; the Save button shows \"Saving…\" and the IGNORE boxes are greyed out. "
                  "Then the table reloads. No red error box is shown under the control bar.")

CASES = [
    c(1, "Approve (N) counts rows that are not ignored, including unsaved Ignore ticks", "High",
      ["supply-protection", "functional"], "Functional",
      "the number in \"Approve (N)\" equals the rows that are not ignored, and an unsaved Ignore tick lowers it at once.",
      PRE + " The Plan window has 200 rows or fewer and at least one row that is not ignored.", ["AC1"], ["SP business rule 5"],
      [OPEN_SP,
       ("Count the rows in the table that are not faded (not ignored). Look at the Approve button at the right of the control bar.", "",
        "The button reads \"Approve (N)\", where N equals the number of rows that are not faded."),
       ("Tick the IGNORE box of the first row that is not faded. Do not click Save.", "",
        "The row is faded. The Approve button shows one less than in step 2."),
       ("Untick the same IGNORE box.", "", "The row is no longer faded. The Approve button shows the same number as in step 2.")],
      notes="Does not click Approve; no data is changed.", types=["Functional (UI behaviour)", "UI states and messages"]),

    c(2, "Flex window does not count blocked or escalated rows", "Medium", ["supply-protection", "functional", "ui-state"], "Functional",
      "in the Flex window, rows with OUTCOME \"blocked\" or \"escalated\" are not counted; with nothing to approve the button reads \"Approve\" and is greyed out.",
      PRE, ["AC1"], ["SP business rule 5", "SP A1 (data-dependent)"],
      [OPEN_SP, TO_FLEX,
       ("Count the rows that are not faded and whose OUTCOME badge reads \"auto-applied\" (not \"blocked\" or \"escalated\").", "",
        "The number of such rows is noted (it can be 0)."),
       ("Look at the Approve button in the control bar.", "",
        "If the number noted is 0, the button reads \"Approve\" (no number) and is greyed out. Otherwise it reads \"Approve (N)\" with N equal to the number noted."),
       ("If the button reads \"Approve\" and is greyed out, click it.", "",
        "Nothing happens: no \"Working…\", no reload, no error.")],
      notes="Does not approve anything (the button is only clicked when it is greyed out).",
      types=["Functional (UI behaviour)", "UI states and messages"]),

    c(3, "Approve all pending rows in the Plan window", "Critical",
      ["supply-protection", "functional", "positive", "not-repeatable"], "Functional",
      "clicking \"Approve (N)\" approves all counted rows at once; they leave the table, and the cards and distribution panel refresh.",
      PRE_APPROVE, ["AC1", "AC2"], ["SP A11: cards and distribution panel can lag up to about 5 minutes", "Team decision 7: no confirmation or success message",
                                    "Team decision 9: card values are not checked"],
      [OPEN_SP,
       ("Write down the number N on \"Approve (N)\" and the SKU names of the first two rows that are not faded (rows A and B).", "",
        "N, row A and row B are noted."),
       ("Click \"Approve (N)\".", "", APPROVE_RELOAD),
       ("Look at the table.", "",
        "Rows A and B are no longer in the table. Only faded (ignored) rows remain, or the table shows \"No recommendations for this window.\" if there were none."),
       ("Look at the Approve button.", "", "It reads \"Approve\" (no number) and is greyed out."),
       ("Look above the summary cards and in the distribution panel straight after the reload.", "",
        "\"Updating…\" shows above the cards while they reload; then the cards show values again."),
       ("Wait 5 minutes, then refresh the browser (press F5).", "Wait: 5 minutes",
        "In the \"Days of Cover Distribution\" panel, every group shows \"0 SKUs\" (all open rows were approved; ignored rows are not counted).")],
      notes=NR, extra_min=5, types=["Functional (UI behaviour)", "UI states and messages"]),

    c(4, "Saved ignored rows are not approved and stay in the table", "High",
      ["supply-protection", "functional", "not-repeatable"], "Functional",
      "a row with a saved Ignore is left out of the approval and is still in the table afterwards.",
      PRE_APPROVE, ["AC1", "AC2"], [],
      [OPEN_SP,
       ("Find the first row that is not faded. Write down its SKU name (row A).", "", "Row A is noted."),
       ("Tick row A's IGNORE box and click \"Save (1)\".", "", SAVE_OK),
       ("Click the \"Approve (N)\" button.", "", APPROVE_RELOAD),
       ("Look at the table.", "",
        "Row A is still in the table, faded, with its IGNORE box ticked. Rows that were not faded before step 4 are no longer in the table."),
       ("Cleanup: untick row A's IGNORE box and click \"Save (1)\".", "",
        "Row A is no longer faded. The button reads \"Approve (1)\".")],
      notes=NR, types=["Functional (UI behaviour)"]),

    c(5, "Unsaved Ignore tick keeps the row out of the approval", "Medium",
      ["supply-protection", "functional", "not-repeatable"], "Functional",
      "a row ticked but not saved is not approved; the tick itself is thrown away by the reload.",
      PRE_APPROVE, ["AC1"], ["SP business rule 7"],
      [OPEN_SP,
       ("Find the first row that is not faded. Write down its SKU name (row A) and the number on \"Approve (N)\".", "", "Row A and N are noted."),
       ("Tick row A's IGNORE box. Do not click Save.", "",
        "Row A is faded. The Approve button shows one less than N. The Save button reads \"Save (1)\"."),
       ("Click the Approve button.", "", APPROVE_RELOAD),
       ("Find row A in the table.", "",
        "Row A is still in the table. It is not faded and its IGNORE box is not ticked (the unsaved tick was thrown away). The Approve button reads \"Approve (1)\".")],
      notes=NR, types=["Functional (UI behaviour)"]),

    c(6, "Order quantity of 0 on one row: the other rows are still approved", "High",
      ["supply-protection", "functional", "negative", "known-defect", "not-repeatable"], "Functional",
      "when one counted Plan row has an order quantity of 0, the other rows are approved and only that row shows an error.",
      PRE_APPROVE.replace(" In the Plan window, every row counted by Approve has REC QTY above 0 and no saved Override of 0.", ""),
      ["AC1", "AC2"], ["Team decision 8: all-or-nothing on a 0 quantity is a defect", "SP A2: the exact error text is secondary"],
      [OPEN_SP,
       ("Find the first row that is not faded and shows a number box in OVERRIDE (row A), and the next such row (row B). Write down both SKU names.", "",
        "Rows A and B are noted."),
       ("In row A's OVERRIDE box, select the number and type 0. Click \"Save (1)\".", "0", SAVE_OK + " Row A's box shows 0."),
       ("Click the \"Approve (N)\" button.", "", "The button shows \"Working…\", then the page reloads."),
       ("Look at the red box under the control bar.", "", "A red error is shown that names row A's order quantity of 0 as the problem."),
       ("Look at the table.", "",
        "Row A is still in the table with Override 0. Row B and the other rows that were not faded are no longer in the table (they were approved).")],
      notes=("Known defect (team decision 8): today Approve fails for every row with \"Cannot approve recommendations: … order quantity must be greater than 0\" "
             "and nothing is approved. " + NR),
      types=["Functional (UI behaviour)", "Negative input", "UI states and messages"]),

    c(7, "Approve all pending rows using only the keyboard", "Medium",
      ["supply-protection", "accessibility", "not-repeatable"], "Accessibility",
      "the Approve button can be reached and pressed with the keyboard, with a visible focus outline.",
      PRE_APPROVE, ["AC1"], [],
      [OPEN_SP,
       ("Click on an empty part of the control bar, then press Tab until the \"Approve (N)\" button has the focus.", "",
        "A focus outline is visible on \"Approve (N)\"."),
       ("Press Enter.", "", APPROVE_RELOAD + " The button then reads \"Approve\" and is greyed out.")],
      notes=NR, types=["Accessibility"]),
]

ACS = {
    "AC1": "\"Approve (N)\" counts not-approved, not-ignored rows (incl. unsaved ticks); Flex excludes blocked/escalated; greyed \"Approve\" when none; \"Working…\"; ignored rows not approved",
    "AC2": "After approval the page reloads; approved rows leave the table; cards and distribution panel refresh",
}

PAGE_MODEL = {
    "story": KEY, "page": "Supply Protection (control bar)", "path": "Left menu > Plan > Supply Protection",
    "fields": [],
    "actions": [{"name": "Approve (N)", "disabled_until": "at least one countable row", "busy": "Working…",
                 "success": "no message; table reloads, approved rows drop out", "confirmation": "none"}],
    "other_elements": ["Save (N) (Approve uses saved values only)", "Ignore checkboxes", "Red error box"],
    "figma": [],
}

UI_TYPES = [
    ("Smoke", True, "Covered by AUR-202-TC01 (Approve button visible); not repeated here"),
    ("Functional (UI behaviour)", True, "Approve count and approval (AC1, AC2)"),
    ("Form validation", False, "No input fields in this story"),
    ("Negative input", True, "Order quantity of 0 (team decision 8)"),
    ("Boundary value", False, "No limits in this story"),
    ("Equivalence partitioning", False, "Row groups (ignored / blocked / escalated / countable) are covered by the functional cases"),
    ("UI flow", False, "One page"),
    ("UI states and messages", True, "Greyed \"Approve\", \"Working…\", red error"),
    ("Visual / layout", False, "No Figma given"),
    ("Accessibility", True, "Always (at least one case per page)"),
    ("Responsive", False, "Covered for the page in AUR-203-TC16"),
    ("Cross-browser", False, "No supported-browser list"),
    ("Display formats / localization", False, "No formats in this story"),
]

FLAGS = [
    ("Approver role for TEST_USER", "SP A13 / AUR-205 open question 1: a user who can Save may still get \"Role '…' required to approve\". "
     "All approve cases assume TEST_USER can approve.", "Team to confirm before running TC03–TC07."),
    ("Fresh data for each approve case", "TC03–TC07 each need fresh recommendation data, because approving cannot be undone "
     "(AUR-205 open question 6).", "Team to confirm how and how often dev data can be reset."),
    ("Cards and distribution refresh (TC03)", "SP A11: cards and the distribution panel can lag for about 5 minutes. TC03 waits 5 minutes. "
     "Its last check assumes all open Plan rows fit in the table (200 rows or fewer).", "Team to confirm the wait time."),
    ("Unsaved Override edits on Approve", "AUR-205 open question 4: Approve does not save pending Override edits. No case checks this, "
     "because the approved row leaves the table and the saved value cannot be seen afterwards.", "Team to decide whether a case is needed."),
    ("Error text for the 0-quantity row (TC06)", "Team decision 8 sets the outcome (only that row fails), but not the message text. "
     "TC06 checks only that a red error names row A.", "Team to confirm the intended message."),
]

SKIPPED = [
    "Viewer / Planner accounts getting \"Missing supply.protection.action permission\" (other roles are out of scope).",
    "Concurrent approvals, deadlock and timeout messages, workflow registry errors: backend behaviour, not UI testing.",
    "Confirmation pop-up and success message (team decision 7: none exist).",
    "Approving single rows (not possible on the page).",
]

REVIEW_NOTES = [
    "Round 1: TC01 and TC02 check the Approve count without clicking Approve, so they stay repeatable; only TC03–TC07 are labelled not-repeatable.",
    "Round 1: removed the planned case for unsaved Override edits on Approve: its result cannot be seen on screen after the row is approved. Moved to open flags.",
    "Round 2: \"Negative input\" applied but TC06 (order quantity 0) was not tagged with it; tagged. No other findings.",
]
