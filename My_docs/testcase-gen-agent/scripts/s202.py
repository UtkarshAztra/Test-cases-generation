from common import tc, SP_PRE, OPEN_SP, TO_FLEX, TO_PLAN, REFRESH

KEY = "AUR-202"
D = "—"


def c(n, *a, **k):
    return tc(f"{KEY}-TC{n:02d}", *a, req=KEY, **k)


PLAN_CARDS = ("Look at the four summary cards under the control bar.", "",
              "The cards are titled \"REVENUE AT RISK\", \"SKUS AT RISK\", \"SERVICE LEVEL\" and \"PLAN ORDERS\" "
              "(shown in capitals; the story names them \"Revenue at Risk\", \"SKUs at Risk\", \"Service Level\" and \"Plan Orders\"). Each card shows a value.")
FLEX_CARDS = ("Look at the four summary cards under the control bar.", "",
              "The cards are titled \"REVENUE AT RISK\", \"FLEX TRIGGERS\", \"AUTO-APPLIED\" and \"ESCALATIONS\" "
              "(the story names them \"Revenue at Risk\", \"Flex Triggers\", \"Auto-applied\" and \"Escalations\"). Each card shows a value.")

CASES = [
    c(1, "Open Supply Protection from the left menu", "Critical", ["supply-protection", "smoke", "positive"], "Smoke",
      "the Supply Protection page opens from the left menu and shows its main parts in the Plan window.",
      SP_PRE, ["AC1", "AC3", "AC5"], ["SP A1 (data depends on the test environment)"],
      [OPEN_SP,
       ("Look at the left menu.", "", "\"Supply Protection\" is highlighted under the Plan group, and no other menu item is highlighted."),
       ("Look at the control bar at the top of the page.", "",
        "It shows \"Vendor\", \"Distribution\", the title \"Supply Protection — External (Vendor)\", \"DC All DCs\", the \"WINDOW\" switch with \"Plan window\" and \"Flex window\", and an \"Approve\" button (\"Approve (N)\" when there are rows to approve)."),
       PLAN_CARDS,
       ("Look below the cards.", "",
        "The \"Risk Alerts\" panel is on the left and the \"Days of Cover Distribution\" panel is on the right."),
       ("Scroll down to the table.", "",
        "The table \"Planned Order Recommendations\" is shown with a \"Save\" button above it on the right.")],
      types=["Smoke"]),

    c(2, "Open Supply Protection from the Search box (Ctrl+K)", "Medium", ["supply-protection", "flow", "positive"], "Functional",
      "the page can also be reached through the command bar.",
      SP_PRE, ["AC1"], ["pages-index.md: the command bar lists \"Supply Protection\""],
      [("Press Ctrl+K (⌘K on Mac).", "", "A search box with the placeholder \"Search or navigate...\" opens over a dimmed page."),
       ("Type the page name.", "Supply Protection", "\"Supply Protection\" is listed in the results."),
       ("Click \"Supply Protection\" in the results.", "",
        "The search box closes and the Supply Protection page opens. The top bar shows \"Plan › Supply Protection\".")],
      types=["UI flow"]),

    c(3, "Vendor is selected and Distribution is greyed out with a hover text", "Medium",
      ["supply-protection", "ui-state"], "Functional",
      "only the Vendor channel can be used; Distribution is disabled and says why.",
      SP_PRE, ["AC2"], [],
      [OPEN_SP,
       ("Look at the \"Vendor\" and \"Distribution\" buttons at the left of the control bar.", "",
        "\"Vendor\" is shown as selected (dark background). \"Distribution\" is greyed out."),
       ("Move the mouse over \"Distribution\" and wait 2 seconds.", "",
        f"The hover text \"Internal transfers {D} coming soon\" is shown."),
       ("Click \"Distribution\".", "",
        "Nothing changes: \"Vendor\" stays selected, the title still reads \"Supply Protection — External (Vendor)\" and the table is unchanged.")],
      types=["UI states and messages"]),

    c(4, "Plan window is selected when the page opens", "High", ["supply-protection", "functional", "positive"], "Functional",
      "the page always opens on the Plan window, also after a browser refresh while the Flex window was shown.",
      SP_PRE, ["AC3"], ["SP business rule 1: the chosen window is not remembered (AUR-202 open question 2)"],
      [OPEN_SP,
       ("Look at the \"WINDOW\" switch in the control bar.", "",
        "It has two options, \"Plan window\" and \"Flex window\". \"Plan window\" is selected (dark background)."),
       TO_FLEX,
       ("Refresh the browser (press F5) and wait until the table has loaded.", "",
        "\"Plan window\" is selected again and the table is titled \"Planned Order Recommendations\".")],
      types=["Functional (UI behaviour)", "UI states and messages"]),

    c(5, "Switching to Flex window reloads cards, panels and table for the Flex window", "High",
      ["supply-protection", "functional", "positive"], "Functional",
      "clicking \"Flex window\" shows loading texts and then the Flex cards, alerts, distribution and table.",
      SP_PRE, ["AC4", "AC6"], ["The loading texts can be very short; the browser's network throttling is used to slow them down"],
      [OPEN_SP,
       ("Press F12, open the Network tab and set throttling to \"Slow 3G\". Keep the developer tools open.", "Slow 3G",
        "Network throttling is set to Slow 3G."),
       ("In the control bar, click \"Flex window\" and look at the page straight away.", "",
        "\"Updating…\" shows above the summary cards and \"Loading recommendations…\" shows as the first line of the table."),
       ("Wait until \"Loading recommendations…\" is gone. Set throttling back to \"No throttling\" and close the developer tools.", "",
        "\"Flex window\" is selected."),
       FLEX_CARDS,
       ("Look at the two panels below the cards.", "",
        "The left panel is titled \"Flex Alerts\" and the right panel is titled \"Flex Outcome Distribution\"."),
       ("Look at the table.", "",
        "The table is titled \"Flex Recommendations\" and the tag \"Flex window · committed slushy orders\" is shown above it on the right.")],
      types=["Functional (UI behaviour)", "UI states and messages"]),

    c(6, "Switching back to Plan window shows the Plan cards, panels and table", "High",
      ["supply-protection", "functional", "positive"], "Functional",
      "clicking \"Plan window\" after the Flex window brings back all Plan window content.",
      SP_PRE, ["AC4", "AC5"], [],
      [OPEN_SP, TO_FLEX, TO_PLAN,
       PLAN_CARDS,
       ("Look at the two panels below the cards.", "",
        "The left panel is titled \"Risk Alerts\" and the right panel is titled \"Days of Cover Distribution\"."),
       ("Look at the table.", "",
        "The table is titled \"Planned Order Recommendations\" and the tag \"Plan window · new orders at fence\" is shown above it on the right.")],
      types=["Functional (UI behaviour)"]),

    c(7, "Plan window cards show their sub-texts", "Medium", ["supply-protection", "ui-state"], "Functional",
      "each Plan window card shows a value and its sub-text.",
      SP_PRE, ["AC5"], ["Team decision 9: values and amount formats are not checked"],
      [OPEN_SP,
       ("Look at each of the four summary cards.", "",
        "\"REVENUE AT RISK\" shows an amount and \"if no action taken\"; \"SKUS AT RISK\" shows a number and \"need action this window\"; "
        "\"SERVICE LEVEL\" shows a percentage and \"current baseline\"; \"PLAN ORDERS\" shows a number and \"vendor → DC\".")],
      types=["UI states and messages"]),

    c(8, "Flex window cards show their sub-texts", "Medium", ["supply-protection", "ui-state"], "Functional",
      "each Flex window card shows a value and its sub-text.",
      SP_PRE, ["AC6"], ["Team decision 9: values and amount formats are not checked"],
      [OPEN_SP, TO_FLEX,
       ("Look at each of the four summary cards.", "",
        "\"REVENUE AT RISK\" shows an amount and \"if no action taken\"; \"FLEX TRIGGERS\" shows a number and \"committed orders in slushy\"; "
        f"\"AUTO-APPLIED\" shows a number and \"within vendor flex bounds\"; \"ESCALATIONS\" shows a number and \"exceed bounds {D} review\".")],
      types=["UI states and messages"]),

    c(9, "Switching window throws away unsaved edits without a warning", "Medium",
      ["supply-protection", "functional", "negative"], "Functional",
      "unsaved Override edits are lost when the window is switched, and no warning is shown (intended, team decision 4).",
      SP_PRE, ["AC4"], ["SP A7 / team decision 4: no warning is intended"],
      [OPEN_SP,
       ("In the table, find the first row whose OVERRIDE column shows a number box (not \"—\"). Write down its SKU name and Override value.", "",
        "The row and its Override value are noted."),
       ("Click in that row's OVERRIDE box, select the number and type a new one.", "150 (or 151 if the box already shows 150)",
        "The box shows the new number. The button above the table reads \"Save (1)\"."),
       ("In the control bar, click \"Flex window\".", "",
        "No warning or pop-up appears. The page switches to the Flex window and the button reads \"Save\" (greyed out)."),
       TO_PLAN,
       ("Look at the row noted in step 2.", "",
        "Its OVERRIDE box shows the value written down in step 2, not the new number. The button reads \"Save\" (greyed out).")],
      notes="No data is saved by this case.", types=["Functional (UI behaviour)", "UI states and messages"]),

    c(10, "Switch windows using only the keyboard", "Medium", ["supply-protection", "accessibility"], "Accessibility",
      "the window switch can be reached and used with the keyboard.",
      SP_PRE, ["AC3", "AC4"], [],
      [OPEN_SP,
       ("Click on an empty part of the control bar, then press Tab until \"Flex window\" has the focus.", "",
        "A focus outline is visible on \"Flex window\"."),
       ("Press Enter.", "", "\"Flex window\" is selected and the table is titled \"Flex Recommendations\" once loading ends."),
       ("Press Shift+Tab until \"Plan window\" has the focus, then press Enter.", "",
        "A focus outline was visible on \"Plan window\". \"Plan window\" is selected and the table is titled \"Planned Order Recommendations\".")],
      types=["Accessibility"]),

    c(11, "Fast switching ends on the last window clicked", "Medium", ["supply-protection", "functional"], "Functional",
      "when the window is switched several times quickly, the page ends up showing the window that was clicked last.",
      SP_PRE, ["AC4"], [],
      [OPEN_SP,
       ("Click \"Flex window\", \"Plan window\" and \"Flex window\" quickly one after the other (within about 2 seconds).", "",
        "\"Flex window\" is selected."),
       ("Wait until \"Loading recommendations…\" and \"Updating…\" are gone.", "",
        "The table is titled \"Flex Recommendations\", the panels are titled \"Flex Alerts\" and \"Flex Outcome Distribution\", and the cards are the Flex cards (\"FLEX TRIGGERS\", \"AUTO-APPLIED\", \"ESCALATIONS\").")],
      types=["Functional (UI behaviour)"]),
]

ACS = {
    "AC1": "Left menu > Plan > Supply Protection opens the page; top bar shows Plan and Supply Protection",
    "AC2": "Vendor selected; Distribution greyed out with hover \"Internal transfers — coming soon\"",
    "AC3": "Window switch with Plan window / Flex window; Plan window selected on open",
    "AC4": "Switching reloads cards, alerts, distribution and table; \"Updating…\" and \"Loading recommendations…\"",
    "AC5": "Plan window cards: Revenue at Risk, SKUs at Risk, Service Level, Plan Orders",
    "AC6": "Flex window cards: Revenue at Risk, Flex Triggers, Auto-applied, Escalations",
}

PAGE_MODEL = {
    "story": KEY, "page": "Supply Protection", "path": "Left menu > Plan > Supply Protection (or Ctrl+K > Supply Protection); address AURORA_URL/supply",
    "fields": [],
    "actions": [{"name": "Vendor", "state": "selected, no effect"},
                {"name": "Distribution", "state": "disabled", "hover": "Internal transfers — coming soon"},
                {"name": "Plan window / Flex window", "default": "Plan window", "loading": ["Updating…", "Loading recommendations…"]},
                {"name": "DC: All DCs", "state": "does nothing (DC filter not built)"}],
    "other_elements": ["Summary cards (4 per window)", "Risk Alerts / Flex Alerts panel", "Days of Cover / Flex Outcome Distribution panel",
                       "Planned Order Recommendations / Flex Recommendations table"],
    "figma": [],
}

UI_TYPES = [
    ("Smoke", True, "Always"),
    ("Functional (UI behaviour)", True, "Window switch (AC3, AC4)"),
    ("Form validation", False, "No input fields in this story"),
    ("Negative input", False, "No input fields in this story"),
    ("Boundary value", False, "No limits in this story"),
    ("Equivalence partitioning", False, "No ranges or input groups in this story"),
    ("UI flow", True, "Reaching the page from the menu and from the command bar (AC1)"),
    ("UI states and messages", True, "Disabled Distribution with hover text, loading texts, selected window"),
    ("Visual / layout", False, "No Figma given; layout parts are checked in the smoke case"),
    ("Accessibility", True, "Always (at least one case per page)"),
    ("Responsive", False, "No screen sizes for this page in the story; table scrolling is covered in AUR-203"),
    ("Cross-browser", False, "No supported-browser list"),
    ("Display formats / localization", False, "Team decision 9: amounts and formats are not checked"),
]

FLAGS = [
    ("Card titles shown in capitals", "The screen shows the card titles in capital letters (\"SKUS AT RISK\"), the story writes them in normal case "
     "(\"SKUs at Risk\"). Cases name both. This is display styling, not a defect.", "None; information only."),
    ("Refresh goes back to Plan window (TC04)", "AUR-202 open question 2 (is not remembering the window intended?) is still open. "
     "TC04 expects the documented behaviour (back to Plan window).", "Team to confirm; update TC04 if the window should be remembered."),
    ("\"DC: All DCs\" not tested", "AUR-202 open question 3 is open: the button looks like a drop-down but does nothing. No case was written for it.",
     "Team to decide whether a case should check that it does nothing."),
    ("Empty data looks like a load failure", "AUR-202 open question 4 / SP A1: cases assume both windows have rows. An empty page can also "
     "mean the data failed to load with no error.", "Team to confirm the test environment data before the run."),
]

SKIPPED = [
    "Roles other than TEST_USER's (Viewer, no role): other accounts are out of scope for this run.",
    "Exact card values and amount formats (team decision 9).",
]

REVIEW_NOTES = [
    "Round 1: the smoke case also checked the card titles in normal case; changed every card check to name the on-screen capitals as seen in the screenshots.",
    "Round 1: added TC11 (fast switching) for the window switch, the only real action in the story.",
    "Round 2: no new findings. All cases pass the automated quality checks.",
]
