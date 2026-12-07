"""Port parity: the agent's rule checker gives 0 issues on the Phase 0 gold cases (as build.py did)."""
import json

import pytest

from testcase_gen.agent.check_rules import check, estimate_minutes
from testcase_gen.agent.rules import load_settings
from testcase_gen.tests.conftest import GOLD_DIR, PKG

STORIES = ["AUR-201", "AUR-202", "AUR-203", "AUR-204", "AUR-205"]
GOLD_ACS = json.loads((PKG / "eval" / "gold" / "acs.json").read_text(encoding="utf-8"))
GOLD_UI = json.loads((PKG / "eval" / "gold" / "ui_types.json").read_text(encoding="utf-8"))


def gold(key):
    return json.loads((GOLD_DIR / f"{key}-testcases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("key", STORIES)
def test_gold_has_no_issues(key):
    d = gold(key)
    assert check(d["test_cases"], GOLD_ACS[key], {"ui_types": GOLD_UI[key]}, load_settings()) == []


def test_gold_case_count():
    assert sum(len(gold(k)["test_cases"]) for k in STORIES) == 83


@pytest.mark.parametrize("key", STORIES)
def test_gold_without_plan_or_settings(key):
    d = gold(key)
    assert check(d["test_cases"], d["acceptance_criteria"], None, None) == []


def test_estimate_formula_matches_gold():
    cases = [c for k in STORIES for c in gold(k)["test_cases"]]
    diff = [c["id"] for c in cases if estimate_minutes(c) != c["estimated_minutes"]]
    # common.tc(): ceil(steps + extra_min); only these two gold cases used extra waiting minutes
    assert diff == ["AUR-201-TC29", "AUR-205-TC03"]
