"""One mutation per rule -> exactly one issue of the expected kind."""
import copy
import json

import pytest

from testcase_gen.agent.check_rules import Issue, check, estimate_minutes
from testcase_gen.agent.rules import load_settings
from testcase_gen.tests.conftest import GOLD_DIR, PKG

GOLD_ACS = json.loads((PKG / "eval" / "gold" / "acs.json").read_text(encoding="utf-8"))
GOLD_UI = json.loads((PKG / "eval" / "gold" / "ui_types.json").read_text(encoding="utf-8"))
S = load_settings()


def load(key):
    d = json.loads((GOLD_DIR / f"{key}-testcases.json").read_text(encoding="utf-8"))
    return copy.deepcopy(d["test_cases"])


def run(key, cases, **kw):
    return check(cases, GOLD_ACS[key], {"ui_types": GOLD_UI[key]}, S, **kw)


def find(cases, pred):
    return next(c for c in cases if pred(c))


def _drop_cover(cs):
    for c in cs:
        c["covers"] = [a for a in c["covers"] if a != "AC2"]


def _dup_id(cs):
    cs[1]["id"] = cs[0]["id"]


def _vague(cs):
    cs[0]["steps"][0]["expected_outcome"] += " The page loads properly."


def _empty_outcome(cs):
    cs[0]["steps"][0]["expected_outcome"] = "  "


def _no_goal(cs):
    cs[0]["description"] = cs[0]["description"].replace("Goal:", "Aim:")


def _page_second(cs):
    c = cs[0]
    c["labels"][0], c["labels"][1] = c["labels"][1], c["labels"][0]


def _plain(cs):
    run_labels = {"known-defect", "needs-confirmation", "blocked", "not-repeatable", "run-last"}
    return find(cs, lambda c: not run_labels & set(c["labels"]) and "Known defect" not in c["description"])


def _add_label(label):
    def f(cs):
        _plain(cs)["labels"].append(label)
    return f


def _approve_unlabelled(cs):
    c = find(cs, lambda c: "not-repeatable" in c["labels"] and "Approve" in c["summary"])
    c["labels"].remove("not-repeatable")


def _email(cs):
    cs[0]["steps"][0]["input_data"] = "user@corp.com"


def _draft(cs):
    cs[0]["status"] = "Draft"


def _untag_responsive(cs):
    for c in cs:
        c["ui_test_types"] = [t for t in c["ui_test_types"] if t != "Responsive"]


MUTATIONS = [
    ("AUR-201", _drop_cover, "coverage"),
    ("AUR-202", _dup_id, "ids"),
    ("AUR-202", _vague, "vague word"),
    ("AUR-202", _empty_outcome, "empty step"),
    ("AUR-202", _no_goal, "description"),
    ("AUR-202", _page_second, "labels"),
    ("AUR-204", _add_label("known-defect"), "known-defect"),
    ("AUR-204", _add_label("blocked"), "blocked"),
    ("AUR-204", _add_label("needs-confirmation"), "needs-confirmation"),
    ("AUR-204", _add_label("run-last"), "run-last"),
    ("AUR-204", _add_label("not-repeatable"), "not-repeatable"),
    ("AUR-205", _approve_unlabelled, "not-repeatable"),
    ("AUR-202", _email, "credentials"),
    ("AUR-202", _draft, "fields"),
    ("AUR-201", _untag_responsive, "ui type"),
]


@pytest.mark.parametrize("key,mutate,kind", MUTATIONS, ids=[f"{m[0]}-{m[2]}-{i}" for i, m in enumerate(MUTATIONS)])
def test_one_mutation_one_issue(key, mutate, kind):
    cs = load(key)
    assert run(key, cs) == []
    mutate(cs)
    iss = run(key, cs)
    assert len(iss) == 1, iss
    assert isinstance(iss[0], Issue) and iss[0].kind == kind


def test_vague_word_is_whole_word():
    cs = load("AUR-202")
    cs[0]["steps"][0]["expected_outcome"] += " The networks list and the Inappropriate flag."
    assert run("AUR-202", cs) == []


def test_example_emails_are_not_credentials():
    cs = load("AUR-202")
    cs[0]["steps"][0]["input_data"] = "someone@example.com"
    assert run("AUR-202", cs) == []


def test_plan_none_skips_ui_type_check():
    cs = load("AUR-201")
    _untag_responsive(cs)
    assert check(cs, GOLD_ACS["AUR-201"], None, S) == []


# ---------- T14 agent-only checks ----------

def _agent(c, **extra):
    c.update({"saves_data": False, "extra_minutes": 0}, **extra)
    c["estimated_minutes"] = estimate_minutes(c)
    return c


def test_estimate_formula():
    assert estimate_minutes({"steps": [{}] * 4}) == 4
    assert estimate_minutes({"steps": [{}] * 5, "extra_minutes": 15}) == 20


def test_agent_case_clean_passes():
    cs = load("AUR-204")
    c = find(cs, lambda c: "put the original values back" in c["description"])
    _agent(c, saves_data=True)
    assert run("AUR-204", cs) == []


def test_estimate_mismatch():
    cs = load("AUR-202")
    _agent(cs[0])["estimated_minutes"] += 3
    iss = run("AUR-202", cs)
    assert [i.kind for i in iss] == ["estimate"]


def test_saves_data_without_cleanup():
    cs = load("AUR-204")
    c = find(cs, lambda c: "put the original values back" in c["description"])
    c["steps"] = [s for s in c["steps"] if not s["step_description"].startswith("Cleanup")]
    _agent(c, saves_data=True)
    assert [i.kind for i in run("AUR-204", cs)] == ["cleanup"]


@pytest.mark.parametrize("field,value", [("labels", None), ("category", "Regression"), ("priority", "Urgent"),
                                         ("module", "Billing")])
def test_qmetry_lists(field, value):
    cs = load("AUR-202")
    if field == "labels":
        cs[0]["labels"].append("made-up")
    else:
        cs[0][field] = value
    iss = run("AUR-202", cs)
    if field == "priority":                         # priority is also a schema enum; checker still reports it
        assert "qmetry" in [i.kind for i in iss]
    else:
        assert [i.kind for i in iss] == ["qmetry"]


def test_assumption_ids_in_ui_map():
    cs = load("AUR-201")
    ui_map = {"names": {}, "questions": [],
              "assumptions": [{"id": f"Login A{n}", "text": "t", "source": "page.md"} for n in (1, 2, 3)]}
    assert run("AUR-201", cs, ui_map=ui_map) == []
    cs[0]["description"] = cs[0]["description"].replace("Assumptions: ", "Assumptions: Login A99; ", 1)
    iss = run("AUR-201", cs, ui_map=ui_map)
    assert [(i.kind, i.detail) for i in iss] == [("assumptions", "cites assumption A99 not in the UI map")]


def test_gold_has_no_agent_fields_so_new_checks_skip():
    cs = load("AUR-201")
    tc29 = find(cs, lambda c: c["id"] == "AUR-201-TC29")
    assert tc29["estimated_minutes"] != estimate_minutes(tc29)   # extra wait in Phase 0
    assert run("AUR-201", cs) == []
