import copy
import json

import pytest

from testcase_gen.agent.config import load_config
from testcase_gen.agent.llm import FakeAdapter, LLMClient
from testcase_gen.runner import translate as T
from testcase_gen.tests.conftest import FIXTURES

FX = FIXTURES / "llm" / "translate"
PAGE = {"page": "Login (Sign in)", "fields": [{"name": "Email"}, {"name": "Password"}]}
CASE = {
    "id": "AUR-201-TC03", "story": "AUR-201", "summary": "Sign in", "labels": ["login"],
    "description": "Goal: x\nPreconditions: signed out", "page_model": PAGE,
    "steps": [
        {"step_no": 1, "step_description": "Open Sign in.", "input_data": "AURORA_URL", "expected_outcome": ""},
        {"step_no": 2, "step_description": "Type email and password.",
         "input_data": "Email: TEST_USER\nPassword: TEST_PASSWORD", "expected_outcome": ""},
        {"step_no": 3, "step_description": "Press Enter.", "input_data": "", "expected_outcome": "Home opens."},
    ],
}


def _fx(name):
    return (FX / name).read_text(encoding="utf-8")


def _client(*responses):
    cfg = load_config(overrides={"llm": {"provider": "fake"}})
    fake = FakeAdapter().queue("translate", *responses)
    return LLMClient(cfg, fake), fake


def test_translate_caches_and_second_call_is_free(tmp_out):
    client, fake = _client(_fx("valid_tc03.json"))
    s1 = T.translate(CASE, PAGE, client, tmp_out)
    assert len(fake.calls) == 1
    assert s1["case"] == "AUR-201-TC03" and s1["source_hash"] == T.source_hash(CASE, PAGE)
    p = tmp_out / "AUR-201" / "scripts" / "AUR-201-TC03.json"
    assert json.loads(p.read_text(encoding="utf-8")) == s1
    s2 = T.translate(CASE, PAGE, client, tmp_out)
    assert len(fake.calls) == 1 and s2 == s1
    # the prompt carries the case, the page model and the snippets, not secrets
    sys_msg, user_msg = fake.calls[0]["messages"]
    assert "sign_in" in sys_msg["content"] and "AUR-201-TC03" in user_msg["content"]


def test_change_invalidates_cache_and_approval(tmp_out):
    client, fake = _client(_fx("valid_tc03.json"), _fx("valid_tc03.json").replace("Home", "Home page"))
    T.translate(CASE, PAGE, client, tmp_out)
    ap = T.write_approval("AUR-201", tmp_out)
    assert "| AUR-201-TC03 |" in ap.read_text(encoding="utf-8")
    assert not T.is_approved("AUR-201", tmp_out)
    # a person approves
    text = ap.read_text(encoding="utf-8").replace("| false |  |  |", "| true | Test lead | 2026-12-04 |")
    ap.write_text(text, encoding="utf-8")
    assert T.is_approved("AUR-201", tmp_out)
    T.write_approval("AUR-201", tmp_out)          # re-writing keeps an unchanged approval
    assert T.is_approved("AUR-201", tmp_out)
    # one step changes -> re-translated, approval gone
    c2 = copy.deepcopy(CASE)
    c2["steps"][2]["expected_outcome"] = "Home page opens."
    T.translate(c2, PAGE, client, tmp_out)
    assert len(fake.calls) == 2
    assert not T.is_approved("AUR-201", tmp_out)
    T.write_approval("AUR-201", tmp_out)
    assert "| AUR-201-TC03 |" in ap.read_text(encoding="utf-8") and "| true |" not in ap.read_text(encoding="utf-8")


def test_approve_click_is_reasked_then_invalid(tmp_out):
    bad = _fx("approve_click.json")
    client, fake = _client(bad, bad, bad)
    with pytest.raises(T.ScriptInvalid) as ei:
        T.translate(CASE, PAGE, client, tmp_out)
    assert len(fake.calls) == 3                     # first try + llm.schema_retries (2)
    assert "never_click" in fake.calls[1]["messages"][-1]["content"]
    assert "never_click" in " ".join(ei.value.errors)
    assert not (tmp_out / "AUR-201" / "scripts" / "AUR-201-TC03.json").exists()
    assert (tmp_out / "AUR-201" / "scripts" / "AUR-201-TC03.invalid.json").exists()


def test_approve_click_then_fixed(tmp_out):
    client, fake = _client(_fx("approve_click.json"), _fx("valid_tc03.json"))
    s = T.translate(CASE, PAGE, client, tmp_out)
    assert len(fake.calls) == 2 and T.validate(s, CASE) == []


def test_translate_all_marks_invalid_none(tmp_out):
    c2 = copy.deepcopy(CASE)
    c2["id"] = "AUR-201-TC04"
    bad = _fx("approve_click.json")
    client, fake = _client(_fx("valid_tc03.json"), bad, bad, bad)
    out = T.translate_all([CASE, c2], client, tmp_out)
    assert out["AUR-201-TC03"] is not None and out["AUR-201-TC04"] is None
    assert T.is_approved("AUR-201", tmp_out) is False


def test_no_scripts_not_approved(tmp_out):
    assert T.is_approved("AUR-209", tmp_out) is False


def test_snippets_are_valid_actions():
    from testcase_gen.agent import schemas
    sn = T.load_snippets()
    assert {"sign_in", "open_supply_protection", "switch_window", "save", "refresh", "pick_row"} <= set(sn)
    for name, s in sn.items():
        acts = [{"step": 1, **a} for a in s["actions"]]
        assert schemas.validate("action_script", {"case": "x", "source_hash": "y", "actions": acts}) == [], name
        assert not any("approve" in json.dumps(a).lower() for a in acts)


def test_flag_values_are_not_typed_text():
    base = {"case": CASE["id"], "source_hash": "x", "actions": [
        {"step": 1, "do": "goto", "target": "/login"},
        {"step": 2, "do": "fill", "label": "Email", "value": "$TEST_USER"},
        {"step": 3, "do": "expect_disabled", "role": "button", "name": "Sign in", "value": "enabled"},
        {"step": 3, "do": "expect_text", "text": "Home", "value": "absent"},
    ]}
    assert T.validate(base, CASE) == []
    typed = copy.deepcopy(base)
    typed["actions"][1]["value"] = "enabled"          # same word typed into a box is still checked
    assert any("not a literal" in e for e in T.validate(typed, CASE))
    odd = copy.deepcopy(base)
    odd["actions"][2]["value"] = "Secret123"           # anything else on a check verb is still checked
    assert any("not a literal" in e for e in T.validate(odd, CASE))


def _wrong_pw_case():
    c = copy.deepcopy(CASE)
    c["steps"][1]["step_description"] = "Type TEST_USER in Email and WrongPass123! in Password."
    c["steps"][1]["input_data"] = "Email: TEST_USER\nPassword: WrongPass123!"
    return c


def _script(*actions):
    return {"case": CASE["id"], "source_hash": "x", "actions": [
        {"step": 1, "do": "goto", "target": "/login"}, *actions,
        {"step": 3, "do": "press", "key": "Enter"}, {"step": 3, "do": "wait_for_text", "text": "Home"}]}


def test_real_login_is_refused_where_the_step_gives_another_value():
    c = _wrong_pw_case()
    bad = _script({"step": 2, "do": "fill", "label": "Email", "value": "$TEST_USER"},
                  {"step": 2, "do": "fill", "label": "Password", "value": "$TEST_PASSWORD"})
    errs = T.validate(bad, c)
    assert any("not TEST_PASSWORD" in e for e in errs) and not any("not TEST_USER" in e for e in errs)
    good = _script({"step": 2, "do": "fill", "label": "Email", "value": "$TEST_USER"},
                   {"step": 2, "do": "fill", "label": "Password", "value": "WrongPass123!"})
    assert T.validate(good, c) == []


def test_checks_never_name_a_token_and_runner_steps_are_not_manual():
    s = _script({"step": 2, "do": "fill", "label": "Email", "value": "$TEST_USER"},
                {"step": 2, "do": "expect_text", "text": "$TEST_USER"})
    assert any("holds a $ token" in e for e in T.validate(s, CASE))
    m = {"case": CASE["id"], "source_hash": "x",
         "actions": [{"step": 1, "manual": True, "why": "Opening an incognito window cannot be automated"}]}
    assert any("must not be manual" in e for e in T.validate(m, CASE))
    ok = {"case": CASE["id"], "source_hash": "x",
          "actions": [{"step": 1, "manual": True, "why": "Session expiry needs a working day"}]}
    assert T.validate(ok, CASE) == []
