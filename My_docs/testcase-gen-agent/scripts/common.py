"""Shared helpers for the Aurora Phase 0 test case generation."""
import math

SP_MODULE = "Supply Protection"


def tc(id, summary, priority, labels, category, goal, pre, covers, assumptions, steps,
       notes=None, extra_min=0, module=SP_MODULE, req=None, types=None):
    desc = [f"Test ID: {id}", f"Goal: {goal}", f"Preconditions: {pre}",
            f"Acceptance criteria covered: {', '.join(covers) if covers else 'None directly (story description / UI docs)'}",
            f"Assumptions: {'; '.join(assumptions) if assumptions else 'None'}"]
    if notes:
        desc.append(f"Notes: {notes}")
    return {
        "id": id,
        "summary": summary,
        "description": "\n".join(desc),
        "priority": priority,
        "labels": labels,
        "status": "New",
        "owner": "",
        "category": category,
        "estimated_minutes": math.ceil(len(steps) * 1 + extra_min),
        "module": module,
        "requirement_id": req,
        "covers": covers,
        "ui_types": types or [],
        "steps": [{"step_no": i + 1, "step_description": s, "input_data": d, "expected_outcome": e}
                  for i, (s, d, e) in enumerate(steps)],
    }


# ---------- Supply Protection shared steps ----------
SP_PRE = ("Signed in to Aurora as TEST_USER (password TEST_PASSWORD, real values given separately) "
          "and the Home page is open. The test environment has recommendations in the Plan window and the Flex window (SP A1).")
SP_PRE_EDIT = SP_PRE + " TEST_USER can save changes on Supply Protection."

OPEN_SP = ("In the left menu, under the Plan group, click \"Supply Protection\".", "",
           "The Supply Protection page opens. The top bar shows \"Plan › Supply Protection\". "
           "In the control bar, \"Plan window\" is selected. The table \"Planned Order Recommendations\" has rows and no \"Loading recommendations…\" line is shown.")

TO_FLEX = ("In the control bar, next to \"WINDOW\", click \"Flex window\". Wait until \"Loading recommendations…\" is no longer shown in the table.", "",
           "\"Flex window\" is selected. The table is titled \"Flex Recommendations\" and has rows.")

TO_PLAN = ("In the control bar, next to \"WINDOW\", click \"Plan window\". Wait until \"Loading recommendations…\" is no longer shown in the table.", "",
           "\"Plan window\" is selected. The table is titled \"Planned Order Recommendations\".")

SAVE_OK = ("The button shows \"Saving…\" for a moment, then the table reloads. No red error box appears under the control bar. "
           "The button reads \"Save\" (no number) and is greyed out. The \"reason (optional)\" box under the row is gone.")

REFRESH = ("Refresh the browser (press F5). Wait until \"Loading recommendations…\" is no longer shown.", "",
           "The Supply Protection page reloads with \"Plan window\" selected.")


def pick_row(letter="A", window="Plan"):
    cond = "whose OVERRIDE column shows a number box (not \"—\") and whose IGNORE box is not ticked" if window == "Plan" \
        else "whose IGNORE box is not ticked"
    return (f"In the table, find the first row {cond}. Write down its SKU name (row {letter}) and the number in its OVERRIDE box.", "",
            f"Row {letter} is found; its SKU name and Override value are noted.")


QUALITY_BANNED = ["works", "correctly", "properly", "as expected", "appropriate", "should work"]
