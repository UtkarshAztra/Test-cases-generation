"""Review details summary (spec Phase1/improvements/review-details/02, plan T5)."""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from testcase_gen.ui import review_summary as RS
from testcase_gen.ui import store as S

ROOT = Path(__file__).resolve().parents[2]
PKG = Path(__file__).resolve().parents[1]
REAL = ["AUR-201", "AUR-202", "AUR-203"]


def _case(cid, covers=("AC1",), **kw):
    c = {"id": cid, "summary": f"Case {cid}", "priority": "High", "covers": list(covers),
         "steps": [{"step_no": 1, "step_description": "Click Save.", "input_data": "", "expected_outcome": "Saved."}]}
    c.update(kw)
    return c


def _file(cases, acs=None, rounds=None, open_flags=None, source="agent", story="S-1"):
    return {"story": story, "generated": "2026-12-10", "note": "run r1",
            "acceptance_criteria": acs if acs is not None else {"AC1": "First", "AC2": "Second"},
            "test_cases": cases, "review_rounds": rounds if rounds is not None else [],
            "open_flags": open_flags or [], "ui": {"version": "v", "source": source}}


def _round(n, rule=(), flags=(), quality=()):
    return {"round": n, "rule_issues": list(rule), "flags": list(flags), "quality_issues": list(quality)}


def _q(case, rule, detail="d", fix="f"):
    return {"case": case, "rule": rule, "detail": detail, "fix": fix}


def _rules(r, cid):
    return {x["id"]: x for x in r["cases"][cid]["rules"]}


# ---------------------------------------------------------------- catalogue and mapping

def _real(s):
    p = ROOT / "out" / s / f"{s}-testcases.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


@pytest.mark.parametrize("s", REAL)
def test_rule_id_real_files(s):
    d = _real(s)
    if not d:
        pytest.skip(f"out/{s} not present")
    texts = [q["rule"] for r in d.get("review_rounds") or [] for q in r.get("quality_issues") or []]
    assert texts
    assert [t for t in texts if RS.rule_id(t) == "O"] == []


def test_rule_id_keywords():
    assert RS.rule_id("One goal per test case") == "Q1"
    assert RS.rule_id("Every expected outcome is clearly pass or fail") == "Q5"
    assert RS.rule_id("Use only the sources given in this conversation. Do not invent fields.") == "A1"
    assert RS.rule_id("UI test cases only: never write or suggest security, regression") == "A4"
    assert RS.rule_id("Priority rules: Low is for layout") == "P1"
    assert RS.rule_id("Something new") == "O"


def test_kind_rule_all_kinds():
    src = (PKG / "agent" / "check_rules.py").read_text(encoding="utf-8")
    kinds = set(re.findall(r'add\("([a-z -]+)"', src))
    assert kinds, "no kinds found in check_rules.py"
    expect = {"vague word": "Q6", "empty step": "Q3", "not-repeatable": "Q7", "credentials": "A2",
              "labels": "A3", "known-defect": "A3", "blocked": "A3", "needs-confirmation": "A3",
              "run-last": "A3", "fields": "A3", "coverage": None, "ui type": None, "ids": None}
    for k in kinds:
        if k == "description":
            continue
        assert k in expect, f"new checker kind '{k}': map it in review_summary.kind_rule"
        assert RS.kind_rule(k, "") == expect[k], k
    assert RS.kind_rule("description", "missing Goal:") == "Q1"
    assert RS.kind_rule("description", "missing Preconditions:") == "Q2"
    assert RS.kind_rule("description", "missing Acceptance criteria covered:") == "Q8"
    assert RS.kind_rule("description", "missing Assumptions:") == "A3"
    assert RS.kind_rule("something-new", "") == "A3"


def test_catalogue_matches_playbook():
    q = (PKG / "knowledge" / "playbook" / "quality_rules.md").read_text(encoding="utf-8")
    p = (PKG / "knowledge" / "playbook" / "priority_rules.md").read_text(encoding="utf-8")
    for r in RS.RULES:
        if r["id"].startswith("Q"):
            assert r["text"] in q, f"{r['id']} text drifted from quality_rules.md"
    for name in ("Critical", "High", "Medium", "Low"):
        assert f"| {name} |" in p
    assert len(RS.RULES) == 13


# ---------------------------------------------------------------- per case

def test_pass_fail_stale():
    cases = [_case("S-1-TC01"), _case("S-1-TC02")]
    rounds = [_round(1, quality=[_q("S-1-TC01", "Exact test data is given"), _q("S-1-TC02", "One goal per test case")])]
    d = _file(cases, rounds=rounds, source="edit")
    base = {"S-1-TC01": copy.deepcopy(cases[0]), "S-1-TC02": copy.deepcopy(cases[1])}
    base["S-1-TC02"]["summary"] = "old"
    live = [{"kind": "vague word", "case": "S-1-TC02", "detail": "step 1: 'works'"}]
    r = RS.summarise(d, live_issues=live, baseline_cases=base, steps={})
    a, b = _rules(r, "S-1-TC01"), _rules(r, "S-1-TC02")
    assert a["Q4"]["state"] == "fail" and a["Q4"]["by"] == "reviewer" and a["Q4"]["fix"] == "f"
    assert r["cases"]["S-1-TC01"]["edited"] is False
    assert r["cases"]["S-1-TC02"]["edited"] is True
    assert b["Q1"]["state"] == "stale"
    assert b["Q6"]["state"] == "fail" and b["Q6"]["by"] == "code"


def test_totals_pass_all_excludes_stale():
    cases = [_case("S-1-TC01"), _case("S-1-TC02"), _case("S-1-TC03")]
    rounds = [_round(1, quality=[_q("S-1-TC01", "One goal"), _q("S-1-TC02", "One goal")])]
    base = {c["id"]: copy.deepcopy(c) for c in cases}
    base["S-1-TC02"]["steps"] = []
    r = RS.summarise(_file(cases, rounds=rounds, source="edit"), live_issues=[], baseline_cases=base)
    assert r["totals"] == {"cases": 3, "pass_all": 1, "with_issues": 1, "edited_since_review": 1, "other_notes": 0}
    assert r["top_rules"] == [{"id": "Q1", "short": "One goal", "cases": ["S-1-TC01"]}]


def test_other_rule_kept():
    r = RS.summarise(_file([_case("S-1-TC01")], rounds=[_round(1, quality=[_q("S-1-TC01", "Brand new rule")])]))
    row = _rules(r, "S-1-TC01")["O"]
    assert row["state"] == "fail" and "Brand new rule" in row["detail"]
    assert r["totals"]["other_notes"] == 1 and r["totals"]["with_issues"] == 1


def test_case_without_covers_fails_q8():
    r = RS.summarise(_file([_case("S-1-TC01", covers=())]))
    assert _rules(r, "S-1-TC01")["Q8"]["state"] == "fail"


def test_edited_none_banner():
    r = RS.summarise(_file([_case("S-1-TC01")], rounds=[_round(1, quality=[_q("S-1-TC01", "One goal")])],
                           source="edit"), baseline_cases=None)
    assert r["banner"] == RS.BANNER
    assert r["cases"]["S-1-TC01"]["edited"] is None
    assert _rules(r, "S-1-TC01")["Q1"]["state"] == "fail"


def test_added_case_marked():
    cases = [_case("S-1-TC01"), _case("S-1-TC09")]
    r = RS.summarise(_file(cases, source="edit"), baseline_cases={"S-1-TC01": copy.deepcopy(cases[0])})
    assert r["cases"]["S-1-TC09"]["edited"] is True and r["cases"]["S-1-TC09"]["added"] is True
    assert r["cases"]["S-1-TC01"]["edited"] is False


# ---------------------------------------------------------------- coverage

def test_coverage_gap_and_ac_note():
    flags = [{"type": "Functional (UI behaviour)", "reason": "AC1 needs a return check", "fix": "x", "case": "S-1-TC01"}]
    r = RS.summarise(_file([_case("S-1-TC01")], rounds=[_round(1, flags=flags)]))
    acs = {a["id"]: a for a in r["coverage"]["acs"]}
    assert acs["AC1"]["state"] == "covered" and acs["AC1"]["cases"] == ["S-1-TC01"]
    assert acs["AC1"]["notes"][0]["case"] == "S-1-TC01"
    assert acs["AC2"]["state"] == "gap" and acs["AC2"]["cases"] == []
    assert (r["coverage"]["covered"], r["coverage"]["total"]) == (1, 2)


def test_type_note_without_ac():
    flags = [{"type": "Visual / layout", "reason": "Plan marks type as not applying", "fix": "x", "case": None}]
    r = RS.summarise(_file([_case("S-1-TC01")], rounds=[_round(1, flags=flags)]))
    assert r["coverage"]["type_notes"] == 1
    assert all(not a["notes"] for a in r["coverage"]["acs"])


# ---------------------------------------------------------------- rounds

def _two_rounds():
    r1 = _round(1, rule=[{"kind": "credentials", "case": "S-1-TC01", "detail": "x"}],
                quality=[_q("S-1-TC02", "One goal"), _q("S-1-TC01", "Exact test data")])
    r2 = _round(2, rule=[{"kind": "credentials", "case": "S-1-TC01", "detail": "x"}],
                quality=[_q("S-1-TC02", "Cases are independent and repeatable.")])
    written = [_case("S-1-TC01"), _case("S-1-TC02")]
    fixed = copy.deepcopy(written)
    fixed[1]["steps"] = [{"step_no": 1, "step_description": "Other.", "input_data": "", "expected_outcome": "Ok."}]
    fixed[1]["labels"] = ["page", "new"]
    fixed.append(_case("S-1-TC03"))
    steps = {"4-cases-written": written, "5-review-round-1": copy.deepcopy(r1), "5-review-round-2": copy.deepcopy(r2),
             "5-cases-fixed-round-2": fixed}
    return r1, r2, fixed, steps


def test_round_diff_fields():
    r1, r2, fixed, steps = _two_rounds()
    r = RS.summarise(_file(fixed, rounds=[r1, r2]), steps=steps)
    a, b = r["rounds"]
    assert a["fixed"] is True and a["changed"] == [{"case": "S-1-TC02", "fields": ["steps", "labels"]}]
    assert a["added"] == ["S-1-TC03"] and a["removed"] == []
    assert a["counts"] == {"rule": 1, "flag": 0, "quality": 2}
    assert b["fixed"] is False and b["changed"] is None


def test_round_details_survive_redaction():
    r1, r2, fixed, steps = _two_rounds()
    steps["5-review-round-1"]["quality_issues"][0]["detail"] = "[redacted]"
    r = RS.summarise(_file(fixed, rounds=[r1, r2]), steps=steps)
    assert r["rounds"][0]["changed"] is not None


def test_stale_round_file_ignored():
    r1, r2, fixed, steps = _two_rounds()
    steps["5-review-round-1"]["quality_issues"].append(_q("S-1-TC09", "One goal"))
    r = RS.summarise(_file(fixed, rounds=[r1, r2]), steps=steps)
    assert r["rounds"][0]["changed"] is None and r["rounds"][0]["note"] == RS.NOT_AVAILABLE


def test_missing_steps_folder():
    r1, r2, fixed, _ = _two_rounds()
    r = RS.summarise(_file(fixed, rounds=[r1, r2]), steps={})
    assert r["rounds"][0]["note"] == RS.NOT_AVAILABLE
    assert r["rounds"][0]["counts"]["quality"] == 2


def test_vs_prev_counts():
    r1, r2, fixed, steps = _two_rounds()
    r = RS.summarise(_file(fixed, rounds=[r1, r2]), steps=steps)
    assert r["rounds"][0]["vs_prev"] is None
    assert r["rounds"][1]["vs_prev"] == {"gone": 2, "still": 1, "new": 1}


def test_flag_key_ignores_case():
    f1 = {"type": "Visual / layout", "reason": "type not applying", "fix": "x", "case": None}
    f2 = dict(f1, case="S-1-TC01", reason="Plan marks type as not applying")
    r = RS.summarise(_file([_case("S-1-TC01")], rounds=[_round(1, flags=[f1]), _round(2, flags=[f2])]))
    assert r["rounds"][1]["vs_prev"] == {"gone": 0, "still": 1, "new": 0}


def test_last_round_not_fixed():
    r = RS.summarise(_file([_case("S-1-TC01")], rounds=[_round(1, quality=[_q("S-1-TC01", "One goal")])]))
    assert r["rounds"][0]["fixed"] is False and r["available"] is True


# ---------------------------------------------------------------- open

def test_open_groups_and_case():
    of = [{"flag": "Rule issue: credentials", "detail": "S-1-TC01: possible real credential", "action": "a"},
          {"flag": "Missing Smoke", "detail": "No smoke case.", "action": "b"},
          {"flag": "Quality: One goal", "detail": "S-1-TC02: two goals", "action": "c"}]
    cases = [_case("S-1-TC01"), _case("S-1-TC02")]
    base = {c["id"]: copy.deepcopy(c) for c in cases}
    base["S-1-TC02"]["priority"] = "Low"
    r = RS.summarise(_file(cases, open_flags=of, source="edit"), baseline_cases=base)
    assert [(o["group"], o["case"], o["edited"]) for o in r["open"]] == [
        ("Rule issues", "S-1-TC01", False), ("Coverage notes", None, False), ("Quality", "S-1-TC02", True)]


# ---------------------------------------------------------------- missing / bad data

def test_no_review_rounds():
    r = RS.summarise(_file([_case("S-1-TC01")], rounds=[]))
    assert r["available"] is False and r["rounds"] == [] and r["coverage"]["total"] == 2
    assert r["totals"]["pass_all"] == 1


@pytest.mark.parametrize("bad", [None, {}, {"test_cases": None, "review_rounds": "x"},
                                 {"test_cases": [None, 3, {"id": "X"}], "acceptance_criteria": ["AC1", {"id": "AC2"}],
                                  "review_rounds": [None, {"quality_issues": [None, {"case": "X"}]}],
                                  "open_flags": [None, "x"]}])
def test_malformed_never_raises(bad):
    r = RS.summarise(bad, live_issues=[None, {"kind": None}], baseline_cases="x", steps=[1])
    assert isinstance(r, dict) and "available" in r


def test_pure():
    r1, r2, fixed, steps = _two_rounds()
    d = _file(fixed, rounds=[r1, r2])
    before, sb = copy.deepcopy(d), copy.deepcopy(steps)
    RS.summarise(d, live_issues=[{"kind": "credentials", "case": "S-1-TC01", "detail": "x"}], steps=steps)
    assert d == before and steps == sb


# ---------------------------------------------------------------- real KAN-4 (spec §1.2)

def _real_summary(s):
    from testcase_gen.agent import check_rules, rules
    cfg = SimpleNamespace(out_dir=ROOT / "out")
    d = S.load_testcases(cfg, s)
    st = S.load_steps(cfg, s)
    plan = {"ui_types": d["ui_type_plan"]} if d.get("ui_type_plan") else None
    li = [i._asdict() for i in check_rules.check(d["test_cases"], d["acceptance_criteria"], plan,
                                                  rules.load_settings(), ui_map=st.get("2-ui-map")) if i.kind != "qmetry"]
    return d, RS.summarise(d, live_issues=li, baseline_cases=S.agent_baseline(cfg, s, d), steps=st)


def test_real_kan4_if_present():
    if not (ROOT / "out" / "AUR-201" / "AUR-201-testcases.json").exists():
        pytest.skip("out/AUR-201 not present")
    d, r = _real_summary("AUR-201")
    if d.get("generated") != "2026-12-09" or len(d["test_cases"]) != 26:
        pytest.skip("AUR-201 was regenerated; spec §1.2 numbers no longer apply")
    assert r["totals"] == {"cases": 26, "pass_all": 18, "with_issues": 8, "edited_since_review": 0, "other_notes": 0}
    assert sorted(len(t["cases"]) for t in r["top_rules"]) == [1, 1, 2, 2, 2, 2]
    assert {t["short"]: len(t["cases"]) for t in r["top_rules"]}["Steps clear"] == 2
    assert [(a["id"], len(a["cases"]), a["state"], len(a["notes"])) for a in r["coverage"]["acs"]] == [
        ("AC1", 3, "covered", 1), ("AC2", 1, "covered", 0), ("AC3", 11, "covered", 0), ("AC4", 10, "covered", 0),
        ("AC5", 1, "covered", 1)]
    assert r["coverage"]["type_notes"] == 1
    r1, r2 = r["rounds"]
    assert r1["counts"] == {"rule": 3, "flag": 1, "quality": 7} and r1["fixed"]
    assert [c["case"][-4:] for c in r1["changed"]] == ["TC02", "TC07", "TC10", "TC13", "TC14", "TC19", "TC20",
                                                       "TC25", "TC26"]
    assert r2["counts"] == {"rule": 4, "flag": 3, "quality": 7} and not r2["fixed"]
    assert r2["vs_prev"] == {"gone": 8, "still": 3, "new": 11}
    assert len(r["open"]) == 14
    assert [(x["id"], x["state"]) for x in r["cases"]["AUR-201-TC26"]["rules"]] == [("Q3", "fail"), ("A1", "fail")]


# ---------------------------------------------------------------- store loaders

def _cfg(tmp_path):
    return SimpleNamespace(out_dir=tmp_path)


def test_load_step_rejects_bad_name(tmp_path):
    d = tmp_path / "S-1" / "steps"
    d.mkdir(parents=True)
    (d / "4-cases-written.json").write_text("[1]", encoding="utf-8")
    (d / "5-review-round-1.json").write_text("{bad", encoding="utf-8")
    cfg = _cfg(tmp_path)
    assert S.load_step(cfg, "S-1", "4-cases-written") == [1]
    assert S.load_step(cfg, "S-1", "../S-1/steps/4-cases-written") is None
    assert S.load_step(cfg, "S-1", "5-review-round-1") is None
    assert S.load_step(cfg, "S-1", "9-missing") is None
    assert S.load_steps(cfg, "S-1") == {"4-cases-written": [1]}


def test_agent_baseline_source_agent(tmp_path):
    d = _file([_case("S-1-TC01")])
    assert list(S.agent_baseline(_cfg(tmp_path), "S-1", d)) == ["S-1-TC01"]


def _hist(tmp_path, name, source, note, cases):
    h = tmp_path / "S-1" / "history"
    h.mkdir(parents=True, exist_ok=True)
    (h / name).write_text(json.dumps({"note": note, "ui": {"source": source}, "test_cases": cases}), encoding="utf-8")


def test_agent_baseline_from_history(tmp_path):
    _hist(tmp_path, "20261201T000000000000-testcases.json", "agent", "run r0", [_case("S-1-TC07")])
    _hist(tmp_path, "20261210T000000000000-testcases.json", "agent", "run r1", [_case("S-1-TC01", summary="orig")])
    _hist(tmp_path, "20261211T000000000000-testcases.json", "edit", "run r1", [_case("S-1-TC01", summary="e1")])
    (tmp_path / "S-1" / "history" / "20261212T000000000000-testcases.json").write_text("{bad", encoding="utf-8")
    b = S.agent_baseline(_cfg(tmp_path), "S-1", _file([_case("S-1-TC01")], source="edit"))
    assert b["S-1-TC01"]["summary"] == "orig"


def test_agent_baseline_note_mismatch_none(tmp_path):
    _hist(tmp_path, "20261201T000000000000-testcases.json", "agent", "run r0", [_case("S-1-TC01")])
    assert S.agent_baseline(_cfg(tmp_path), "S-1", _file([_case("S-1-TC01")], source="edit")) is None
    assert S.agent_baseline(_cfg(tmp_path / "none"), "S-1", _file([], source="edit")) is None
