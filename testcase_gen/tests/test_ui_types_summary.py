"""Test types summary (spec Phase1/improvements/Phase1/01.test-types-summary): built from ui_type_plan + test_cases[].ui_test_types only."""
import copy
import json
from collections import Counter

import pytest

from testcase_gen.agent import rules
from testcase_gen.tests.conftest import REPO
from testcase_gen.ui.types_summary import USABILITY_NOTE, summarise


def _plan(**overrides):
    """All 13 flagged types; Smoke + Accessibility apply by default, the rest don't."""
    out = []
    for t in rules.FLAGGED_UI_TYPES:
        applies, why = overrides.get(t, (t in rules.ALWAYS_APPLY, f"why {t}"))
        out.append({"type": t, "applies": applies, "why": why})
    return out


def _file(plan, cases, review=None):
    return {"ui_type_plan": plan,
            "test_cases": [{"id": cid, "ui_test_types": types} for cid, types in cases],
            "review": {"ui_type_coverage": review or []}}


def _t(summary, name):
    return next(x for x in summary["types"] if x["type"] == name)


def test_counts_and_order():
    plan = _plan(**{"UI flow": (True, "moves between screens")})
    s = summarise(_file(plan, [("TC1", ["Smoke", "UI flow"]), ("TC2", ["Accessibility"]), ("TC3", ["UI flow"])]))
    assert s["available"] is True
    assert [x["type"] for x in s["types"]] == rules.FLAGGED_UI_TYPES
    assert _t(s, "Smoke")["count"] == 1 and _t(s, "Smoke")["cases"] == ["TC1"]
    assert _t(s, "UI flow")["cases"] == ["TC1", "TC3"] and _t(s, "UI flow")["why"] == "moves between screens"
    assert _t(s, "Accessibility")["count"] == 1
    assert s["applied"] == 3 and s["not_applied"] == 10 and s["gaps"] == 0
    assert _t(s, "Functional (UI behaviour)")["short"] == "Functional"
    assert s["usability_note"] == USABILITY_NOTE


def test_review_coverage_is_ignored():
    stale = [{"type": "Smoke", "applies": True, "why": "x", "cases": ["TC1", "TC2"]}]
    s = summarise(_file(_plan(), [("TC1", ["Smoke"]), ("TC2", ["Visual / layout"])], review=stale))
    assert _t(s, "Smoke")["count"] == 1 and _t(s, "Smoke")["cases"] == ["TC1"]


def test_gap_and_covered_by():
    s = summarise(_file(_plan(**{"Boundary value": (True, "length limits")}), [("TC1", ["Smoke", "Accessibility"])]))
    b = _t(s, "Boundary value")
    assert b["gap"] is True and b["count"] == 0 and s["gaps"] == 1
    s = summarise(_file(_plan(**{"Boundary value": (True, "Covered by TC03 (smoke)")}),
                        [("TC1", ["Smoke", "Accessibility"])]))
    b = _t(s, "Boundary value")
    assert b["gap"] is False and b["covered_by"] is True and s["gaps"] == 0


def test_not_applied_with_cases():
    s = summarise(_file(_plan(), [("TC1", ["Smoke", "Accessibility"]), ("TC26", ["Visual / layout"])]))
    v = _t(s, "Visual / layout")
    assert v["applies"] is False and v["count"] == 1 and v["gap"] is False


def test_normalise_and_duplicates():
    plan = _plan()
    plan[8]["type"] = "Visual / layout (incl. Figma match)"
    s = summarise(_file(plan, [("TC1", ["Visual / layout (incl. Figma match)", "visual / layout"]),
                               ("TC2", ["smoke", "Smoke"])]))
    assert _t(s, "Visual / layout")["count"] == 1 and _t(s, "Visual / layout")["why"] == "why Visual / layout"
    assert _t(s, "Smoke")["cases"] == ["TC2"]
    assert s["other"] == []


def test_other_names():
    s = summarise(_file(_plan(), [("TC1", ["Usability", "Typo type"]), ("TC2", ["Usability"])]))
    assert s["other"] == [{"type": "Typo type", "count": 1, "cases": ["TC1"]},
                          {"type": "Usability", "count": 2, "cases": ["TC1", "TC2"]}]
    assert all(x["type"] != "Usability" for x in s["types"])


@pytest.mark.parametrize("plan", [None, [], "nope"])
def test_no_plan(plan):
    s = summarise({"ui_type_plan": plan, "test_cases": [{"id": "TC1", "ui_test_types": ["Smoke"]}]})
    assert s["available"] is False and s["types"] == []
    assert summarise({})["available"] is False


def test_missing_plan_entry():
    plan = [e for e in _plan() if e["type"] != "Responsive"]
    r = _t(summarise(_file(plan, [])), "Responsive")
    assert r["applies"] is None and r["why"] == "Not in the saved plan" and r["gap"] is False


def test_malformed():
    data = {"ui_type_plan": _plan() + ["junk", None, {"no": "type"}],
            "test_cases": [{"id": "TC1", "ui_test_types": None}, None, {"id": "TC2"}, {"ui_test_types": ["Smoke"]}]}
    s = summarise(data)
    assert s["available"] is True and _t(s, "Smoke")["count"] == 1
    assert summarise({"ui_type_plan": _plan(), "test_cases": None})["available"] is True
    assert summarise(None)["available"] is False


def test_pure():
    data = _file(_plan(), [("TC1", ["Smoke"])])
    before = copy.deepcopy(data)
    summarise(data)
    assert data == before


@pytest.mark.parametrize("key", ["AUR-201", "AUR-202", "AUR-203"])
def test_real_files_if_present(key):
    p = REPO / "out" / key / f"{key}-testcases.json"
    if not p.exists():
        pytest.skip(f"{p} not generated locally")
    data = json.loads(p.read_text(encoding="utf-8"))
    s = summarise(data)
    want = Counter(t for c in data["test_cases"] for t in {rules.normalise_ui_type(x) for x in c["ui_test_types"]})
    plan = {rules.normalise_ui_type(e["type"]): e for e in data["ui_type_plan"]}
    for x in s["types"]:
        assert x["count"] == want.get(x["type"], 0), x["type"]
        assert x["applies"] == plan[x["type"]]["applies"] and x["why"] == plan[x["type"]]["why"]
