import copy

from testcase_gen.eval.step_parity import compare_page_model, compare_plan
from testcase_gen.tests.helpers import gold_eval


def test_gold_vs_gold():
    for st, pm in gold_eval("page_models").items():
        r = compare_page_model(pm, pm)
        assert not r["fields_missing"] and not r["limit_mismatch"] and not r["messages_missing"], st
    for st, ui in gold_eval("ui_types").items():
        r = compare_plan(ui, ui)
        assert r["agree"] == r["of"] == 13, st


def test_one_field_removed():
    pm = gold_eval("page_models")["AUR-204"]
    a = copy.deepcopy(pm)
    a["fields"] = a["fields"][1:]
    assert len(compare_page_model(a, pm)["fields_missing"]) == 1


def test_plan_mismatch():
    ui = gold_eval("ui_types")["AUR-201"]
    a = copy.deepcopy(ui)
    a[0]["applies"] = not a[0]["applies"]
    assert compare_plan(a, ui)["agree"] == 12
