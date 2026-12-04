from common import tc, SP_PRE, OPEN_SP, TO_FLEX, REFRESH

KEY = "AUR-203"
D = "—"


def c(n, *a, **k):
    return tc(f"{KEY}-TC{n:02d}", *a, req=KEY, **k)


PLAN_COLS = "SKU, VENDOR, DC, ZONE, DAYS COVER, SS (Z*), ON HAND, ON ORDER, REC QTY, OVERRIDE, REV AT RISK, IGNORE"
FLEX_COLS = "SKU, VENDOR, DC, DRIVER, DEVIATION, Q ORIGINAL, FLEX Δ, REVISED, OUTCOME, OVERRIDE, REV AT RISK, IGNORE"
DATA_PRE = " The test data has the rows this case needs (see Preconditions); exact rows depend on the environment (SP A1)."

CASES = [
    c(1, "Risk Alerts panel shows at most 6 items with SKU name and vendor · DC", "High",
      ["supply-protection", "functional", "positive"], "Functional",
      "the Plan window alerts panel has the right title, an \"N open\" badge and no more than 6 items, each with SKU name and vendor · DC.",
      SP_PRE, ["AC1"], ["SP alerts panel rules: the badge can count more than 6 rows"],
      [OPEN_SP,
       ("Look at the panel on the left under the summary cards.", "",
        "The panel is titled \"Risk Alerts\" and has a badge on the right reading a number followed by \"open\" (for example \"10 open\")."),
       ("Count the items listed in the panel.", "", "There are 6 items or fewer."),
       ("Look at each item.", "",
        "Each item shows a SKU name on the first line and, on the second line, a vendor name and a DC name separated by \" · \".")],
      types=["Functional (UI behaviour)"]),

    c(2, "Flex Alerts panel shows at most 6 items with SKU name and vendor · DC", "High",
      ["supply-protection", "functional", "positive"], "Functional",
      "the Flex window alerts panel has the right title, an \"N open\" badge and no more than 6 items.",
      SP_PRE, ["AC1"], [],
      [OPEN_SP, TO_FLEX,
       ("Look at the panel on the left under the summary cards.", "",
        "The panel is titled \"Flex Alerts\" and has a badge reading a number followed by \"open\"."),
       ("Count the items and look at each one.", "",
        "There are 6 items or fewer. Each item shows a SKU name (or SKU code) and, below it, a vendor and a DC separated by \" · \".")],
      types=["Functional (UI behaviour)"]),

    c(3, "Alerts panel says \"No open alerts.\" when every row is ignored", "Medium",
      ["supply-protection", "ui-state"], "Functional",
      "the empty state of the alerts panel is shown when there is nothing to show.",
      SP_PRE + " The Flex window has 30 rows or fewer, so every IGNORE box can be ticked by hand.",
      ["AC1"], ["SP alerts panel rules: rows with an Ignore tick, even unsaved, are not shown in the panel"],
      [OPEN_SP, TO_FLEX,
       ("In the table, tick the IGNORE box of every row. Do not click Save.", "", "Every row is shown faded."),
       ("Look at the \"Flex Alerts\" panel.", "", "The panel shows the text \"No open alerts.\" and no items."),
       ("Refresh the browser (press F5) to throw the ticks away.", "",
        "The page reloads with \"Plan window\" selected and the button above the table reads \"Save\" (greyed out). Nothing was saved.")],
      notes="No data is saved by this case.", types=["UI states and messages"]),

    c(4, "Days of Cover Distribution shows four groups with SKU counts and percentages", "High",
      ["supply-protection", "functional", "positive"], "Functional",
      "the Plan window distribution panel has the right title and its four groups.",
      SP_PRE, ["AC2"], ["Team decision 9: the numbers themselves are not checked"],
      [OPEN_SP,
       ("Look at the panel on the right under the summary cards.", "",
        "The panel is titled \"Days of Cover Distribution\" and a legend shows \"0-7d\", \"7-14d\", \"14-30d\" and \"30+d\"."),
       ("Look at the bars in the panel, from top to bottom.", "",
        "There are four bars labelled \"0-7d\", \"7-14d\", \"14-30d\" and \"30+d\", in that order. "
        "Next to each bar a count followed by \"SKUs\" and a percentage are shown (a group with 0 shows \"0 SKUs\" and \"0%\").")],
      types=["Functional (UI behaviour)"]),

    c(5, "Flex Outcome Distribution shows auto-applied, escalated and blocked", "High",
      ["supply-protection", "functional", "positive"], "Functional",
      "the Flex window distribution panel has the right title and its three groups.",
      SP_PRE, ["AC3"], ["Team decision 9: the numbers themselves are not checked"],
      [OPEN_SP, TO_FLEX,
       ("Look at the panel on the right under the summary cards.", "",
        "The panel is titled \"Flex Outcome Distribution\" and a legend shows \"auto-applied\", \"escalated\" and \"blocked\"."),
       ("Look at the bars in the panel, from top to bottom.", "",
        "There are three bars labelled \"auto-applied\", \"escalated\" and \"blocked\", each with a count followed by \"SKUs\" and a percentage.")],
      types=["Functional (UI behaviour)"]),

    c(6, "Planned Order Recommendations table has the Plan window columns", "High",
      ["supply-protection", "functional", "positive"], "Functional",
      "the Plan window table has the right title and its 12 columns in order.",
      SP_PRE, ["AC4"], [],
      [OPEN_SP,
       ("Scroll down to the table and look at its title.", "", "The table is titled \"Planned Order Recommendations\"."),
       ("Read the column headings from left to right (scroll the table sideways if needed).", "",
        f"The headings are, in this order: {PLAN_COLS}.")],
      types=["Functional (UI behaviour)"]),

    c(7, "Flex Recommendations table has the Flex window columns", "High",
      ["supply-protection", "functional", "positive"], "Functional",
      "the Flex window table has the right title and its 12 columns in order.",
      SP_PRE, ["AC5"], [],
      [OPEN_SP, TO_FLEX,
       ("Read the column headings from left to right (scroll the table sideways if needed).", "",
        f"The headings are, in this order: {FLEX_COLS}.")],
      types=["Functional (UI behaviour)"]),

    c(8, "ZONE shows liquid in teal and slushy in purple", "Medium", ["supply-protection", "ui-state"], "Functional",
      "the ZONE badge colour matches the zone for the two zones in the test data.",
      SP_PRE + " The Plan window has at least one \"liquid\" row and one \"slushy\" row.", ["AC6"], ["SP A1"],
      [OPEN_SP,
       ("In the ZONE column, find a row whose badge reads \"liquid\".", "", "The \"liquid\" badge is teal (blue-green)."),
       ("In the ZONE column, find a row whose badge reads \"slushy\".", "", "The \"slushy\" badge is purple.")],
      types=["UI states and messages", "Equivalence partitioning"]),

    c(9, "ZONE shows any other value, such as frozen, in amber", "Medium", ["supply-protection", "ui-state", "blocked"], "Functional",
      "a zone other than liquid or slushy is shown in an amber badge.",
      SP_PRE + " The Plan window has at least one row whose zone is not \"liquid\" or \"slushy\" (for example \"frozen\")." + DATA_PRE + ' BLOCKED: this case can run only when the dev data has a row whose zone is not "liquid" or "slushy" (for example "frozen"); dev had none on 30 Nov 2026.',
      ["AC6"], ["SP A1", "AUR-203 open question 3: amber for frozen is not confirmed as intended"],
      [OPEN_SP,
       ("In the ZONE column, find a row whose badge reads neither \"liquid\" nor \"slushy\".", "Example: frozen",
        "The badge shows the zone text in amber (orange-yellow).")],
      notes="Blocked until dev has a row with another zone (decision 3, 2 Dec 2026); see the review report.", types=["UI states and messages", "Equivalence partitioning"]),

    c(10, "DAYS COVER shows \"Unknown\" when a row has no value", "Medium", ["supply-protection", "ui-state"], "Functional",
      "a row with no days-of-cover value shows \"Unknown\" with a grey, empty bar.",
      SP_PRE + " The Plan window has at least one row with no days-of-cover value.", ["AC7"], ["SP A1"],
      [OPEN_SP,
       ("In the DAYS COVER column, find a row that shows \"Unknown\".", "",
        "The cell shows \"Unknown\" in grey instead of a number of days, and its small bar is empty (grey).")],
      types=["UI states and messages"]),

    c(12, "DAYS COVER colour for one value in each group", "Medium", ["supply-protection", "equivalence", "blocked"], "Functional",
      "one value from each days-of-cover group shows the colour of that group.",
      SP_PRE + " The Plan window has a row with 0 to 7 days, one with 8 to 14 days and one with 15 days or more." + DATA_PRE
      + " BLOCKED: this case can run only when the dev data has a Plan window row in each days-of-cover group (0 to 7, 8 to 14, and 15 days or more); "
        "on 30 Nov 2026 dev had mostly \"0d\" and \"Unknown\" rows.",
      ["AC8"], ["SP A1"],
      [OPEN_SP,
       ("Find a row whose DAYS COVER is between \"0d\" and \"7d\".", "Example: 0d", "The value is red."),
       ("Find a row whose DAYS COVER is between \"8d\" and \"14d\".", "Example: 10d", "The value is amber."),
       ("Find a row whose DAYS COVER is \"15d\" or more.", "Example: 20d", "The value is green.")],
      notes="Blocked until dev has a row in each days-of-cover group (decision 3, 2 Dec 2026); see the review report.",
      types=["Equivalence partitioning"]),

    c(13, "Critical and warning badges leave out ignored rows", "High", ["supply-protection", "functional"], "Functional",
      "the \"N critical\" badge counts red rows and goes down when a red row is ignored, and back up when the tick is removed.",
      SP_PRE + " The Plan window has at least one row whose DAYS COVER is red and not ignored.", ["AC8"], [],
      [OPEN_SP,
       ("Look at the badges next to the table title and write down the number in the red \"critical\" badge.", "",
        "A red badge \"N critical\" and an amber badge \"N warning\" are shown. N critical is noted."),
       ("Find a row whose DAYS COVER is red and whose IGNORE box is not ticked. Tick its IGNORE box. Do not click Save.", "",
        "The row is shown faded. The red badge shows one less than the number noted in step 2."),
       ("Untick the same IGNORE box.", "",
        "The row is no longer faded. The red badge shows the number noted in step 2 again. The button above the table reads \"Save\" (greyed out).")],
      notes="No data is saved by this case.", types=["Functional (UI behaviour)", "UI states and messages"]),

    c(14, "Revenue at Risk card and REV AT RISK cells show amounts", "Medium", ["supply-protection", "ui-state"], "Functional",
      "amounts are shown on the card and in the table; their format and values are not checked.",
      SP_PRE, ["AC9"], ["Team decision 9 / SP A8: no fixed amount format"],
      [OPEN_SP,
       ("Look at the \"REVENUE AT RISK\" card.", "", "The card shows an amount (a value with a currency sign). It is not empty."),
       ("Look at the REV AT RISK column in the table.", "",
        f"Every row shows either an amount or \"{D}\". No cell is empty."),
       TO_FLEX,
       ("Look at the \"REVENUE AT RISK\" card and the REV AT RISK column.", "",
        f"The card shows an amount. Every row's REV AT RISK shows an amount or \"{D}\".")],
      types=["UI states and messages"]),

    c(15, "Risk is shown in text as well as colour", "Medium", ["supply-protection", "accessibility"], "Accessibility",
      "a user who cannot tell colours apart can still read the risk information.",
      SP_PRE, ["AC6", "AC7", "AC8"], [],
      [OPEN_SP,
       ("Look at the ZONE and DAYS COVER cells of the first 5 rows.", "",
        "Each ZONE cell shows the zone as text (for example \"slushy\"). Each DAYS COVER cell shows text (\"Nd\" or \"Unknown\"), not only a coloured bar."),
       ("Look at the badges next to the table title.", "",
        "They read \"N critical\" and \"N warning\" in words, not only as coloured dots.")],
      types=["Accessibility"]),

    c(16, "Narrow window: the table scrolls sideways inside its card", "Low", ["supply-protection", "responsive", "layout"], "Functional",
      "when the window is too narrow, the table can be scrolled sideways and every column can still be reached.",
      SP_PRE, ["AC4"], ["UI patterns section 12: wide tables scroll sideways inside their card"],
      [OPEN_SP,
       ("Press F12, turn on the device toolbar (Ctrl+Shift+M) and set the width to 1024 px.", "Width: 1024 px",
        "The page is shown at 1024 px wide."),
       ("Scroll down to the table and scroll it sideways to the right end (Shift + mouse wheel, or the scroll bar under the table).", "",
        "The table moves sideways inside its card and the last column, IGNORE, can be seen. The left menu and the control bar do not move."),
       ("Turn off the device toolbar and close the developer tools.", "", "The page is shown at full width again.")],
      types=["Responsive"]),
]

ACS = {
    "AC1": "Alerts panel: at most 6 items; Risk Alerts / Flex Alerts; \"N open\"; SKU name and vendor · DC; \"No open alerts.\"",
    "AC2": "Days of Cover Distribution: 0-7d, 7-14d, 14-30d, 30+d with \"N SKUs\" and %",
    "AC3": "Flex Outcome Distribution: auto-applied, escalated, blocked",
    "AC4": "Planned Order Recommendations columns",
    "AC5": "Flex Recommendations columns",
    "AC6": "ZONE badge colours: liquid teal, slushy purple, others amber",
    "AC7": "DAYS COVER \"Unknown\" (grey, empty bar)",
    "AC8": "DAYS COVER colours and the \"N critical\" / \"N warning\" badges (ignored rows not counted)",
    "AC9": "Revenue at Risk card and REV AT RISK cells show amounts (or \"—\")",
}

PAGE_MODEL = {
    "story": KEY, "page": "Supply Protection", "path": "Left menu > Plan > Supply Protection",
    "fields": [],
    "actions": [{"name": "Plan window / Flex window", "default": "Plan window"}],
    "other_elements": ["Alerts panel (max 6 items, \"N open\")", "Distribution panel (4 Plan groups / 3 Flex groups)",
                       "Recommendations table (up to 200 rows, fixed order, no paging, search or sort)",
                       "Badges \"N critical\" / \"N warning\"", "ZONE and DAYS COVER colour rules"],
    "figma": [],
}

UI_TYPES = [
    ("Smoke", True, "Covered by AUR-202-TC01 (page opens with panels and table); not repeated here"),
    ("Functional (UI behaviour)", True, "Panel and table content per window, badge counts (AC1–AC5, AC8)"),
    ("Form validation", False, "No input fields in this story"),
    ("Negative input", False, "No input fields in this story"),
    ("Boundary value", False, "Decision 3 (2 Dec 2026): we test functionality, not numbers; the case checking exact days of cover 7, 8, 14 and 15 was removed"),
    ("Equivalence partitioning", True, "ZONE values and DAYS COVER groups (AC6, AC8)"),
    ("UI flow", False, "One page; no movement between screens"),
    ("UI states and messages", True, "Empty alerts panel, \"Unknown\" cover, colour states"),
    ("Visual / layout", False, "No Figma given; colours are checked in the state cases"),
    ("Accessibility", True, "Always (at least one case per page)"),
    ("Responsive", True, "UI docs: the table scrolls sideways when it does not fit"),
    ("Cross-browser", False, "No supported-browser list"),
    ("Display formats / localization", False, "Team decision 9: amount formats and values are not checked"),
]

FLAGS = [
    ("Data-dependent cases (TC09, TC12)", "Dev data seen on 30 Nov 2026 has mostly \"0d\" and \"Unknown\" rows and no \"frozen\" zone. "
     "TC09 needs a non-liquid/slushy zone and is labelled blocked (decision 3). TC12 needs one row per days-of-cover group and is also labelled blocked. "
     "AUR-203 open question 4 is still open.", "Team to confirm or add test rows; otherwise mark these cases blocked."),
    ("Frozen colour (TC09)", "AUR-203 open question 3: amber for \"frozen\" is not confirmed as intended. TC09 follows AC6 (amber).",
     "Team to confirm."),
    ("Unknown-cover rows in the distribution panel", "AUR-203 open question 1 is open (unknown rows are left out of the panel). No case checks this.",
     "Team to confirm; add a case if a count of unknown rows is wanted."),
    ("200-row limit", "AUR-203 open question 2 is open. No case checks the 200-row limit, because the test data has fewer rows.",
     "Team to confirm; add a case if a message is wanted."),
]

SKIPPED = [
    "Exact amounts, rounding and formats on the card and REV AT RISK cells (team decision 9).",
    "Home page Supply Protection card numbers (team decision 10: dummy data).",
]

REVIEW_NOTES = [
    "Round 1: the AC1 empty state (\"No open alerts.\") had no case and depended on empty data. Added TC03, which uses unsaved Ignore ticks so it can be run on any data without saving.",
    "Round 1: split the DAYS COVER colour check into a boundary case (TC11) and an equivalence case (TC12).",
    "Update 2 Dec 2026 (decision 3): removed TC11 (exact days of cover 7, 8, 14, 15), because we test functionality, not numbers. TC09 (frozen zone) labelled blocked until dev has such a row.",
    "Update 3 Dec 2026 (decision 3): TC12 (one days-of-cover value per colour group) also labelled blocked, because dev may not have rows in each group.",
    "Round 2: no new findings. All cases pass the automated quality checks.",
]
