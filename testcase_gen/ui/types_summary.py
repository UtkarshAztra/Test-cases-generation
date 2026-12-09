"""Test types summary for one story: which playbook UI test types apply and how many saved cases each has.

Built only from the saved case file (`ui_type_plan` and `test_cases[].ui_test_types`). Pure: no I/O, no LLM.
`review.ui_type_coverage` is deliberately not used - it is not recomputed after fix rounds or UI edits."""
from __future__ import annotations

from testcase_gen.agent import rules

SHORT = {
    "Smoke": "Smoke",
    "Functional (UI behaviour)": "Functional",
    "Form validation": "Validation",
    "Negative input": "Negative",
    "Boundary value": "Boundary",
    "Equivalence partitioning": "Equivalence",
    "UI flow": "UI flow",
    "UI states and messages": "States & messages",
    "Visual / layout": "Visual / layout",
    "Accessibility": "Accessibility",
    "Responsive": "Responsive",
    "Cross-browser": "Cross-browser",
    "Display formats / localization": "Formats",
}
USABILITY_NOTE = "Usability: checklist, not counted as cases"
MISSING_WHY = "Not in the saved plan"


def _list(v) -> list:
    return v if isinstance(v, list) else []


def summarise(data: dict) -> dict:
    """Saved case file -> test types summary. Never raises on a malformed file."""
    data = data if isinstance(data, dict) else {}
    plan = _list(data.get("ui_type_plan"))
    empty = {"available": False, "applied": 0, "not_applied": 0, "gaps": 0, "types": [], "other": [],
             "usability_note": USABILITY_NOTE}
    by_type = {}
    for e in plan:
        if isinstance(e, dict) and e.get("type"):
            by_type.setdefault(rules.normalise_ui_type(str(e["type"])), e)
    if not by_type:
        return empty

    flagged = set(rules.FLAGGED_UI_TYPES)
    ids: dict[str, list[str]] = {}
    for c in _list(data.get("test_cases")):
        if not isinstance(c, dict):
            continue
        cid = str(c.get("id") or "")
        seen = set()
        for t in _list(c.get("ui_test_types")):
            n = rules.normalise_ui_type(str(t or ""))
            if n and n not in seen:
                seen.add(n)
                ids.setdefault(n, []).append(cid)

    types = []
    for t in rules.FLAGGED_UI_TYPES:
        e = by_type.get(t)
        applies = e.get("applies") if e else None
        applies = applies if isinstance(applies, bool) else None
        why = str((e or {}).get("why") or "") if e else MISSING_WHY
        covered_by = why.startswith("Covered by")
        cases = ids.get(t, [])
        types.append({"type": t, "short": SHORT.get(t, t), "applies": applies, "why": why,
                      "covered_by": covered_by, "count": len(cases), "cases": list(cases),
                      "gap": applies is True and not cases and not covered_by})
    other = [{"type": t, "count": len(v), "cases": list(v)} for t, v in sorted(ids.items()) if t not in flagged]
    applied = sum(1 for x in types if x["applies"] is True)
    return {"available": True, "applied": applied, "not_applied": len(types) - applied,
            "gaps": sum(1 for x in types if x["gap"]), "types": types, "other": other,
            "usability_note": USABILITY_NOTE}
