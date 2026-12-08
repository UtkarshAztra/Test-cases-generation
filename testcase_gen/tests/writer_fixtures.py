"""Hand-written writer outputs (NOT copied from gold, per the leakage rule)."""
from __future__ import annotations

from testcase_gen.agent import rules


def case(key: str, covers: list[str], types: list[str], *, label="supply-protection", saves=False,
         words="Save button reads \"Save (1)\"", n_steps=2) -> dict:
    steps = [{"step_no": i + 1, "step_description": f"Step {i + 1} for {key}: click \"Save\".",
              "input_data": "150" if i == 0 else "", "expected_outcome": f"The {words}."} for i in range(n_steps)]
    if saves:
        steps.append({"step_no": n_steps + 1, "step_description": "Put the original Override value back and click Save.",
                      "input_data": "", "expected_outcome": "The original value is shown after reload."})
    tl = {"Smoke": "smoke", "Accessibility": "accessibility", "Boundary value": "boundary",
          "Functional (UI behaviour)": "functional", "Negative input": "negative"}
    return {"outline_key": key, "summary": f"Case {key}",
            "description_parts": {"goal": f"prove {key}", "preconditions": "Signed in as TEST_USER.",
                                  "assumptions": [], "notes": None},
            "priority": "Medium", "labels": [label] + [tl[t] for t in types if t in tl],
            "category": "Functional", "covers": covers, "ui_test_types": types, "steps": steps,
            "saves_data": saves, "irreversible": False, "wrong_signins": 0, "known_defect_expect": None,
            "extra_minutes": 0}


def small_plan(acs: list[str]) -> dict:
    applies = {"Smoke", "Functional (UI behaviour)", "Accessibility", "Boundary value"}
    ui = [{"type": t, "applies": t in applies, "why": "test"} for t in rules.FLAGGED_UI_TYPES]
    outline = [
        {"key": "smoke-open", "title": "open", "ui_types": ["Smoke"], "covers": [acs[0]], "priority": "Critical",
         "labels": ["supply-protection", "smoke"]},
        {"key": "func-ac", "title": "func", "ui_types": ["Functional (UI behaviour)"], "covers": acs,
         "priority": "High", "labels": ["supply-protection", "functional"]},
        {"key": "a11y", "title": "keyboard", "ui_types": ["Accessibility"], "covers": [], "priority": "Medium",
         "labels": ["supply-protection", "accessibility"]},
        {"key": "boundary", "title": "boundary", "ui_types": ["Boundary value"], "covers": [], "priority": "Medium",
         "labels": ["supply-protection", "boundary"]},
    ]
    return with_conditions({"ui_types": ui, "usability_checklist": [], "outline": outline}, acs)


def with_conditions(plan: dict, acs) -> dict:
    """Add a minimal per-AC condition checklist (one condition per AC, checked by the items covering it)."""
    ac_ids = list(acs)  # AC ids (a list of ids, or a dict keyed by id)
    plan["ac_conditions"] = [{"ac": a, "conditions": [{"id": f"{a}.1", "text": f"behaviour of {a}"}]} for a in ac_ids]
    for o in plan["outline"]:
        o["conditions"] = [f"{a}.1" for a in o.get("covers", []) if a in ac_ids]
    return plan


def writer_output_for(plan: dict) -> dict:
    return {"test_cases": [case(o["key"], o["covers"], o["ui_types"]) for o in plan["outline"]]}
