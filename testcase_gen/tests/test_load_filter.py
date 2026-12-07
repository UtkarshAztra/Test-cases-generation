from testcase_gen.agent.config import load_config
from testcase_gen.runner.load_filter import filter_cases, load_cases
from testcase_gen.agent import schemas
from testcase_gen.tests.conftest import FIXTURES, GOLD_DIR

RUN_FIELDS = FIXTURES / "phase0_run_fields.json"


def _gold():
    return load_cases(sorted(GOLD_DIR.glob("AUR-20*-testcases.json")), run_fields=RUN_FIELDS)


def test_load_attaches_story_and_page_model():
    cases = _gold()
    assert len(cases) == 83
    assert all(c["story"] and isinstance(c["page_model"], dict) for c in cases)
    tc29 = next(c for c in cases if c["id"] == "AUR-201-TC29")
    assert tc29["wrong_signins"] == 5
    # a folder works too
    assert len(load_cases(GOLD_DIR)) >= 83


def test_filter_with_irreversible():
    run, skip = filter_cases(_gold(), load_config(), include_irreversible=True)
    blocked = sorted(s["test_id"] for s in skip if s["result"] == "Blocked")
    skipped = sorted(s["test_id"] for s in skip if s["result"] == "Skipped")
    assert blocked == ["AUR-203-TC09", "AUR-203-TC12", "AUR-204-TC02"]
    assert skipped == ["AUR-201-TC29"] + [f"AUR-205-TC0{i}" for i in range(3, 8)]
    assert len(run) + len(skip) == 83
    for s in skip:
        assert schemas.validate("run_result", s) == []
    tc29 = next(s for s in skip if s["test_id"] == "AUR-201-TC29")
    assert tc29["skip_reason"] == "needs 5 wrong sign-ins; limit is 4"


def test_filter_default_skips_irreversible():
    run, skip = filter_cases(_gold(), load_config())
    irr = sorted(s["test_id"] for s in skip if s["skip_reason"] == "irreversible: stores Reason")
    assert irr == ["AUR-204-TC05", "AUR-204-TC14", "AUR-204-TC15", "AUR-204-TC16", "AUR-204-TC21"]
    assert len(skip) == 9 + 5


def test_allow_lockout_and_order():
    run, skip = filter_cases(_gold(), load_config(), include_irreversible=True, allow_lockout=True)
    assert run[-1]["id"] == "AUR-201-TC29"          # the only run-last case
    rest = [c["id"] for c in run[:-1]]
    assert rest[:3] == ["AUR-201-TC01", "AUR-201-TC02", "AUR-201-TC03"]
    from testcase_gen.runner.load_filter import case_sort_key
    assert rest == sorted(rest, key=case_sort_key)


def test_config_limit_used():
    cfg = load_config().with_overrides({"run": {"max_wrong_signins": 1}})
    run, skip = filter_cases(_gold(), cfg, include_irreversible=True)
    reasons = {s["test_id"]: s["skip_reason"] for s in skip}
    assert reasons["AUR-201-TC12"] == "needs 2 wrong sign-ins; limit is 1"
    assert "AUR-201-TC11" not in reasons
