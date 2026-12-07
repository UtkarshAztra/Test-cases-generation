"""Runner tests on the local fixture site (127.0.0.1 only; secrets are fixture values)."""
import json

import pytest

from testcase_gen.agent.config import load_config
from testcase_gen.agent.trace import clear_secrets
from testcase_gen.runner import run_cases as RC
from testcase_gen.runner.guard import Guard, SafetyAbort
from testcase_gen.tests.fixtures.site.server import serve

pw_sync = pytest.importorskip("playwright.sync_api")

SIGN_IN = [
    {"step": 1, "do": "goto", "target": "/login"},
    {"step": 1, "do": "fill", "label": "Email", "value": "$TEST_USER"},
    {"step": 1, "do": "fill", "label": "Password", "value": "$TEST_PASSWORD"},
    {"step": 1, "do": "click", "role": "button", "name": "Sign in"},
    {"step": 1, "do": "wait_for_text", "text": "Home"},
]


def _case(cid, steps, labels=(), **kw):
    return {"id": cid, "story": cid.rsplit("-TC", 1)[0], "summary": f"summary {cid}", "labels": list(labels),
            "priority": "High", "description": "Goal: x",
            "steps": [{"step_no": i + 1, "step_description": d, "input_data": inp, "expected_outcome": exp}
                      for i, (d, inp, exp) in enumerate(steps)], **kw}


SIGNIN_STEP = ("Sign in.", "Email: TEST_USER\nPassword: TEST_PASSWORD", "Home opens.")
WRONG_STEP = ("Sign in with a wrong password.", "Email: TEST_USER\nPassword: WrongPass123!",
              'A red box shows "Invalid email or password".')
WRONG_ACTIONS = [
    {"step": 1, "do": "goto", "target": "/login"},
    {"step": 1, "do": "fill", "label": "Email", "value": "$TEST_USER"},
    {"step": 1, "do": "fill", "label": "Password", "value": "WrongPass123!"},
    {"step": 1, "do": "click", "role": "button", "name": "Sign in"},
    {"step": 1, "do": "expect_text", "text": "Invalid email or password", "where": "page"},
]


@pytest.fixture(scope="module")
def site():
    with serve() as (url, s):
        yield url, s


@pytest.fixture(scope="module")
def browser():
    with pw_sync.sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        yield b
        b.close()


@pytest.fixture
def env(site, monkeypatch):
    url, s = site
    s.reset()
    monkeypatch.setenv("AURORA_ID", s.user)
    monkeypatch.setenv("AURORA_PASSWORD", s.password)
    monkeypatch.setenv("AURORA_URL", url)
    yield url, s
    assert s.approve_count == 0              # invariant for every test in this module
    clear_secrets()


def _cfg(**run):
    base = {"allowed_hosts": ["127.0.0.1"], "step_timeout_ms": 3000, "auto_recheck": 0}
    base.update(run)
    return load_config().with_overrides({"run": base})


@pytest.fixture
def page(env, browser):
    cfg = _cfg()
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    g = Guard(cfg, ctx).install()
    yield ctx.new_page(), g, cfg
    ctx.close()


def test_passing_script(page, env, tmp_out):
    p, g, cfg = page
    case = _case("AUR-201-TC02", [SIGNIN_STEP])
    sr = RC.run_case(p, {"case": case["id"], "actions": SIGN_IN}, g, cfg, case=case, base_url=env[0], out_dir=tmp_out)
    assert not sr.failed and RC.classify(case, sr) == "Pass"
    assert sr.screenshot is None and not (tmp_out / "screenshots").exists()
    assert env[1].state["login_ok"] == 1 and g.wrong_in_a_row == 0


def test_failing_expectation_screenshot_masked(page, env, tmp_out):
    from PIL import Image
    p, g, cfg = page
    case = _case("AUR-201-TC11", [WRONG_STEP], labels=["known-defect"], known_defect_expect="Login failed")
    sr = RC.run_case(p, {"case": case["id"], "actions": WRONG_ACTIONS}, g, cfg, case=case, base_url=env[0],
                     out_dir=tmp_out)
    assert sr.failed_at_step == 1 and sr.actual == 'The page showed "Login failed".'
    assert sr.expected == WRONG_STEP[2]
    assert g.wrong_in_a_row == 1
    shot = tmp_out / sr.screenshot
    assert sr.screenshot == "screenshots/AUR-201-TC11-step1.png" and shot.exists()
    box = p.get_by_label("Email").bounding_box()
    img = Image.open(shot).convert("RGB")
    px = img.getpixel((int(box["x"] + box["width"] / 2), int(box["y"] + box["height"] / 2)))
    assert px[0] > 200 and px[1] < 60 and px[2] > 200, px          # Playwright mask colour (#FF00FF)
    assert RC.classify(case, sr) == "Failed (known defect)"
    assert RC.classify({**case, "known_defect_expect": "Invalid email"}, sr) == "Fail"


def test_approve_click_raises(page, env):
    p, g, cfg = page
    script = {"case": "AUR-205-TC03", "actions": [{"step": 1, "do": "goto", "target": "/supply"},
                                                  {"step": 1, "do": "click", "role": "button", "name": "Approve"}]}
    with pytest.raises(SafetyAbort):
        RC.run_case(p, script, g, cfg, base_url=env[0])
    script2 = {"case": "x", "actions": [{"step": 1, "do": "goto", "target": "/supply"},
                                        {"step": 1, "do": "click", "target": "Approve selected"}]}
    with pytest.raises(SafetyAbort):
        RC.run_case(p, script2, g, cfg, base_url=env[0])
    assert env[1].approve_count == 0


def test_fifth_wrong_signin_never_sent(page, env):
    p, g, cfg = page
    acts = []
    for _ in range(5):
        acts += WRONG_ACTIONS[1:4]
    script = {"case": "AUR-201-TC29", "actions": [WRONG_ACTIONS[0]] + acts}
    with pytest.raises(SafetyAbort):
        RC.run_case(p, script, g, cfg, base_url=env[0])
    p.wait_for_timeout(300)
    assert env[1].state["login_fail"] == 4


def test_other_host_refused(page, env):
    p, g, cfg = page
    with pytest.raises(SafetyAbort):
        RC.run_case(p, {"case": "x", "actions": [{"step": 1, "do": "goto", "target": "/"}]}, g, cfg,
                    base_url="https://example.org")


def test_manual_step_stops_case(page, env):
    p, g, cfg = page
    case = _case("AUR-205-TC02", [SIGNIN_STEP, ("Click Approve.", "", "Rows approved.")])
    script = {"case": case["id"], "actions": SIGN_IN + [{"step": 2, "manual": True, "why": "clicks Approve"}]}
    sr = RC.run_case(p, script, g, cfg, case=case, base_url=env[0])
    assert sr.manual_at == 2 and RC.classify(case, sr) == "Pass"
    assert "Step 2 not run (manual)" in sr.notes[0]


SAVE_CASE_STEPS = [SIGNIN_STEP, ("Open Supply Protection, note row A, type 150 and click Save.", "150",
                                 "The button reads Save and is greyed out.")]
SAVE_ACTIONS = SIGN_IN + [
    {"step": 2, "do": "goto", "target": "/supply"},
    {"step": 2, "do": "note_value", "label": "Override", "row": "#1", "name": "A", "window": "Plan window"},
    {"step": 2, "do": "fill", "label": "Override", "row": "@A", "value": "150"},
    {"step": 2, "do": "click", "role": "button", "name": "Save"},
    {"step": 2, "do": "expect_disabled", "role": "button", "name": "Save"},
]


def test_run_all_restore_failure_stops(env, browser, tmp_out):
    url, s = env
    s.state["fault"] = "silent_after_first"
    c1 = _case("AUR-204-TC05", SAVE_CASE_STEPS, saves_data=True)
    c2 = _case("AUR-204-TC06", [SIGNIN_STEP])
    c3 = _case("AUR-204-TC07", [SIGNIN_STEP])
    scripts = {"AUR-204-TC05": {"case": "AUR-204-TC05", "source_hash": "h", "actions": SAVE_ACTIONS},
               "AUR-204-TC06": {"case": "AUR-204-TC06", "source_hash": "h", "actions": SIGN_IN},
               "AUR-204-TC07": {"case": "AUR-204-TC07", "source_hash": "h", "actions": SIGN_IN}}
    meta = {}
    results, code = RC.run_all([c1, c2, c3], scripts, _cfg(), tmp_out, base_url=url, browser=browser, meta=meta)
    assert code == 2
    assert results[0]["test_id"] == "AUR-204-TC05" and results[0]["restore_ok"] is False
    assert [r["result"] for r in results[1:]] == ["Not finished", "Not finished"]
    assert (tmp_out / "snapshot-before.json").exists()
    assert "restore failed" in meta["aborted"]


def test_run_all_approve_injected_aborts(env, browser, tmp_out, monkeypatch):
    url, s = env
    monkeypatch.setattr(RC, "validate", lambda script, case, cfg=None: [])     # bypass layer 1
    c1 = _case("AUR-205-TC03", [("Click Approve.", "", "Rows approved.")])
    c2 = _case("AUR-205-TC04", [SIGNIN_STEP])
    scripts = {"AUR-205-TC03": {"case": "AUR-205-TC03", "source_hash": "h", "actions": [
        {"step": 1, "do": "goto", "target": "/supply"}, {"step": 1, "do": "click", "role": "button", "name": "Approve"}]},
        "AUR-205-TC04": {"case": "AUR-205-TC04", "source_hash": "h", "actions": SIGN_IN}}
    results, code = RC.run_all([c1, c2], scripts, _cfg(), tmp_out, base_url=url, browser=browser)
    assert code == 2
    assert [r["result"] for r in results] == ["Not finished", "Not finished"]
    assert "SAFETY ABORT" in results[0]["notes"]
    assert s.approve_count == 0
    meta = json.loads((tmp_out / "run-meta.json").read_text(encoding="utf-8"))
    assert meta["guard_counts"]["approve_clicks_blocked"] == 1


def test_run_all_happy_path(env, browser, tmp_out):
    url, s = env
    c1 = _case("AUR-201-TC02", [SIGNIN_STEP])
    c2 = _case("AUR-201-TC11", [WRONG_STEP], labels=["known-defect"], known_defect_expect="Login failed",
               wrong_signins=1)
    c3 = _case("AUR-201-TC21", [("Sign in.", "Email: TEST_USER\nPassword: TEST_PASSWORD", "Nope is shown.")])
    c4 = _case("AUR-204-TC05", SAVE_CASE_STEPS, saves_data=True)
    c5 = _case("AUR-201-TC12", [WRONG_STEP], wrong_signins=1)          # no script -> Skipped
    scripts = {
        "AUR-201-TC02": {"case": "AUR-201-TC02", "source_hash": "h", "actions": SIGN_IN},
        "AUR-201-TC11": {"case": "AUR-201-TC11", "source_hash": "h", "actions": WRONG_ACTIONS},
        "AUR-201-TC21": {"case": "AUR-201-TC21", "source_hash": "h", "actions": SIGN_IN[:4] + [
            {"step": 1, "do": "expect_text", "text": "Nope", "where": "page"}]},
        "AUR-204-TC05": {"case": "AUR-204-TC05", "source_hash": "h", "actions": SAVE_ACTIONS},
        "AUR-201-TC12": None,
    }
    meta = {}
    results, code = RC.run_all([c1, c2, c3, c4, c5], scripts, _cfg(auto_recheck=1), tmp_out, base_url=url,
                               browser=browser, meta=meta)
    by = {r["test_id"]: r for r in results}
    assert code == 0
    assert by["AUR-201-TC02"]["result"] == "Pass"
    assert by["AUR-201-TC11"]["result"] == "Failed (known defect)"
    assert by["AUR-201-TC21"]["result"] == "Fail" and "Recheck: Fail" in by["AUR-201-TC21"]["notes"]
    assert by["AUR-204-TC05"]["result"] == "Pass" and by["AUR-204-TC05"]["restore_ok"] is True
    assert by["AUR-201-TC12"]["result"] == "Skipped" and by["AUR-201-TC12"]["skip_reason"] == "script invalid"
    assert s.state["rows"]["plan"][0]["override"] == 5
    assert meta["data_diffs"] == []
    assert meta["rechecks"] == [{"test_id": "AUR-201-TC21", "first": "Fail", "recheck": "Fail"}]
    assert s.state["login_fail"] == 1
    from testcase_gen.agent import schemas
    for r in results:
        assert schemas.validate("run_result", r) == []
    # no secret value anywhere in the outputs
    blob = json.dumps(results) + (tmp_out / "run-meta.json").read_text(encoding="utf-8")
    assert s.password not in blob and s.user not in blob


def test_run_all_refuses_host(env, tmp_out):
    results, code = RC.run_all([_case("AUR-201-TC02", [SIGNIN_STEP])], {}, _cfg(allowed_hosts=[]), tmp_out,
                               base_url=env[0])
    assert code == 2 and results[0]["result"] == "Not finished"
