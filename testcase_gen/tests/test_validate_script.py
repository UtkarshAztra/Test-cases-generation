import copy

import pytest

from testcase_gen.agent.trace import clear_secrets, register_secret
from testcase_gen.runner.translate import source_hash, validate

CASE = {
    "id": "AUR-201-TC03",
    "labels": ["login"],
    "description": "Goal: x",
    "steps": [
        {"step_no": 1, "step_description": "Open the Sign in page.", "input_data": "AURORA_URL", "expected_outcome": ""},
        {"step_no": 2, "step_description": "Type the email and password.",
         "input_data": "Email: TEST_USER\nPassword: TEST_PASSWORD", "expected_outcome": ""},
        {"step_no": 3, "step_description": "Press Enter.", "input_data": "",
         "expected_outcome": "The Home page opens."},
    ],
}

# design §6 example
SCRIPT = {"case": "AUR-201-TC03", "source_hash": "…", "actions": [
    {"step": 1, "do": "goto", "target": "login"},
    {"step": 2, "do": "fill", "label": "Email", "value": "$TEST_USER"},
    {"step": 2, "do": "fill", "label": "Password", "value": "$TEST_PASSWORD"},
    {"step": 3, "do": "press", "key": "Enter"},
    {"step": 3, "do": "expect_text", "text": "…", "where": "page"},
]}


def _with(*extra, drop=None):
    s = copy.deepcopy(SCRIPT)
    if drop is not None:
        s["actions"].pop(drop)
    s["actions"].extend(extra)
    return s


def test_design_example_is_valid():
    assert validate(SCRIPT, CASE) == []


@pytest.mark.parametrize("script,word", [
    (_with({"step": 3, "do": "click", "role": "button", "name": "Approve"}), "never_click"),
    (_with({"step": 3, "do": "expect_visible", "text": "approve all"}), "never_click"),
    (_with({"step": 2, "do": "fill", "label": "Email", "value": "jane.doe@acme-corp.com"}), "email"),
    (_with({"step": 3, "do": "evaluate", "target": "document.body"}), "not allowed"),
    (_with(drop=4), "no expect"),
])
def test_one_error_each(script, word):
    errs = validate(script, CASE)
    assert len(errs) == 1, errs
    assert word in errs[0]


def test_step_with_no_actions():
    case = copy.deepcopy(CASE)
    case["steps"].append({"step_no": 4, "step_description": "Look.", "input_data": "", "expected_outcome": ""})
    errs = validate(SCRIPT, case)
    assert errs == ["step 4: no actions and not manual"]


def test_manual_step_and_later_steps():
    case = copy.deepcopy(CASE)
    case["steps"].append({"step_no": 4, "step_description": "Click Approve.", "input_data": "",
                          "expected_outcome": "Rows are approved."})
    case["steps"].append({"step_no": 5, "step_description": "Look.", "input_data": "", "expected_outcome": "x"})
    s = _with({"step": 4, "manual": True, "why": "clicks Approve (never clicked)"})
    assert validate(s, case) == []


def test_value_rules():
    case = copy.deepcopy(CASE)
    case["steps"][1]["input_data"] = ('Email: "  " + TEST_USER + "  "\nPassword: the letter "p" 129 times, or TEST_PASSWORD in swapped case\n'
                                      "Other: unknown.user@example.com and WrongPass123!")
    ok = [{"step": 2, "do": "fill", "label": "Email", "value": "  $TEST_USER  "},
          {"step": 2, "do": "fill", "label": "Password", "value": "$REPEAT(p,129)"},
          {"step": 2, "do": "fill", "label": "Email", "value": "unknown.user@example.com"},
          {"step": 2, "do": "fill", "label": "Password", "value": "WrongPass123!"},
          {"step": 2, "do": "fill", "label": "Password", "value": "$TEST_PASSWORD:swapcase"}]
    assert validate(_with(*ok), case) == []
    bad = [{"step": 2, "do": "fill", "label": "Password", "value": "$AURORA_PASSWORD"},
           {"step": 2, "do": "fill", "label": "Password", "value": "$REPEAT(p,77)"},
           {"step": 2, "do": "fill", "label": "Password", "value": "made up"},
           {"step": 1, "do": "goto", "target": "https://evil.invalid/login"}]
    errs = validate(_with(*bad), case)
    assert len(errs) == 4, errs


def test_raw_secret_rejected():
    register_secret("TEST_PASSWORD", "Sup3r-Secret-Value")
    try:
        case = copy.deepcopy(CASE)
        case["steps"][1]["input_data"] += "\nSup3r-Secret-Value"
        errs = validate(_with({"step": 2, "do": "fill", "label": "Password", "value": "Sup3r-Secret-Value"}), case)
        assert len(errs) == 1 and "secret" in errs[0]
    finally:
        clear_secrets()


def test_source_hash_changes_with_steps():
    h1 = source_hash(CASE, {"page": "Login"})
    assert h1 == source_hash(copy.deepcopy(CASE), {"page": "Login"})
    c2 = copy.deepcopy(CASE)
    c2["steps"][2]["expected_outcome"] = "Home opens quickly."
    assert source_hash(c2, {"page": "Login"}) != h1
    assert source_hash(CASE, {"page": "Other"}) != h1
