import copy

from testcase_gen.agent import rules
from testcase_gen.agent.knowledge import Knowledge
from testcase_gen.agent.llm import FakeAdapter
from testcase_gen.agent.plan_cases import check_plan, plan
from testcase_gen.tests.helpers import fake_client, gold_eval, gold_file, story_input


def gold_plan(story: str) -> dict:
    """Gold UI types + an outline derived from the gold cases (one item per case)."""
    g = gold_file(story)
    outline = [{"title": c["summary"], "ui_types": c["ui_test_types"], "covers": c["covers"],
                "priority": c["priority"], "labels": c["labels"]} for c in g["test_cases"]]
    return {"ui_types": gold_eval("ui_types")[story], "usability_checklist": [], "outline": outline}


def test_gold_plan_passes():
    s = rules.load_settings()
    for st in ("AUR-201", "AUR-202", "AUR-203", "AUR-204", "AUR-205"):
        assert check_plan(gold_plan(st), gold_eval("acs")[st], s) == [], st


def test_plan_mutations():
    s = rules.load_settings()
    acs = gold_eval("acs")["AUR-204"]
    p = gold_plan("AUR-204")
    q = copy.deepcopy(p)
    q["ui_types"] = [t for t in q["ui_types"] if t["type"] != "Accessibility"]
    assert len([e for e in check_plan(q, acs, s) if "Accessibility" in e]) == 1
    q = copy.deepcopy(p)
    for o in q["outline"]:
        o["covers"] = [c for c in o["covers"] if c != "AC3"]
    assert [e for e in check_plan(q, acs, s) if "AC3" in e] == ["acceptance criterion AC3 is not covered by any outline item"]
    q = copy.deepcopy(p)
    q["ui_types"].append({"type": "Security", "applies": True, "why": "x"})
    assert len([e for e in check_plan(q, acs, s) if "Security" in e]) == 1


def test_plan_with_fake_assigns_keys(tmp_path):
    p = gold_plan("AUR-205")
    c = fake_client(tmp_path, FakeAdapter().queue("plan", p))
    out = plan(gold_eval("page_models")["AUR-205"], {"assumptions": [], "questions": []}, story_input("AUR-205"),
               Knowledge(), c, rules.load_settings())
    keys = [o["key"] for o in out["outline"]]
    assert len(keys) == 7 and len(set(keys)) == 7
