import json

from jsonschema import Draft202012Validator

from testcase_gen.agent import schemas


def test_all_schemas_valid():
    names = schemas.all_names()
    assert len(names) >= 11
    for n in names:
        Draft202012Validator.check_schema(schemas.load(n))


def test_gold_files_validate(gold_dir):
    total = 0
    for f in sorted(gold_dir.glob("AUR-20*-testcases.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        assert schemas.validate("test_case_file", d) == [], f.name
        total += len(d["test_cases"])
    assert total == 83


def test_bad_status_fails(gold_dir):
    d = json.loads((gold_dir / "AUR-204-testcases.json").read_text(encoding="utf-8"))
    c = dict(d["test_cases"][0], status="Draft")
    assert schemas.validate("test_case", c)


def test_action_script_example_valid():
    s = {"case": "AUR-201-TC03", "source_hash": "x", "actions": [
        {"step": 1, "do": "goto", "target": "login"},
        {"step": 2, "do": "fill", "label": "Email", "value": "$TEST_USER"},
        {"step": 3, "do": "press", "key": "Enter"},
        {"step": 3, "do": "expect_text", "text": "Sign in", "where": "page"},
        {"step": 4, "manual": True, "why": "Approve is never clicked"}]}
    assert schemas.validate("action_script", s) == []
    s["actions"].append({"step": 5, "do": "evaluate"})
    assert schemas.validate("action_script", s)
