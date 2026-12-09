"""run-qmetry: QMetry cases -> dry run plan -> approved run on the local fixture site (no real QMetry)."""
import json
import re
import zipfile

import pytest

from testcase_gen.agent.config import load_config
from testcase_gen.agent.llm import FakeAdapter, LLMClient
from testcase_gen.agent.qmetry import QMetryError
from testcase_gen.agent.trace import clear_secrets
from testcase_gen.runner import qmetry_run as Q

SIGN_IN = [
    {"step": 1, "do": "goto", "target": "/login"},
    {"step": 1, "do": "fill", "label": "Email", "value": "$TEST_USER"},
    {"step": 1, "do": "fill", "label": "Password", "value": "$TEST_PASSWORD"},
    {"step": 1, "do": "click", "role": "button", "name": "Sign in"},
    {"step": 1, "do": "wait_for_text", "text": "Home"},
]
WRONG = [
    {"step": 1, "do": "goto", "target": "/login"},
    {"step": 1, "do": "fill", "label": "Email", "value": "$TEST_USER"},
    {"step": 1, "do": "fill", "label": "Password", "value": "WrongPass123!"},
    {"step": 1, "do": "click", "role": "button", "name": "Sign in"},
    {"step": 1, "do": "expect_text", "text": "Invalid email or password", "where": "page"},
]
SIGNIN_STEP = {"stepDetails": "Sign in.", "testData": "Email: TEST_USER\nPassword: TEST_PASSWORD",
               "expectedResult": "Home opens."}
WRONG_STEP = {"stepDetails": "Sign in with a wrong password.", "testData": "Email: TEST_USER\nPassword: WrongPass123!",
              "expectedResult": 'A red box shows "Invalid email or password".'}
FIVE_WRONG = [{"step": 1, "do": "goto", "target": "/login"}] + [
    a for _ in range(5) for a in WRONG[1:4]] + [WRONG[4]]


class FakeQMetry:
    """Read-only QMetry double: folder Aurora/Login with five cases, one of another story."""
    allow_writes = False

    def __init__(self, cases=None):
        self.calls = []
        self.cases = cases or [
            ("KAN-TC-1", "AUR-201-TC1", "Valid sign in opens Home", ["login"], [SIGNIN_STEP]),
            ("KAN-TC-2", "AUR-201-TC2", "Wrong password shows an error", ["login", "negative"], [WRONG_STEP]),
            ("KAN-TC-3", "AUR-201-TC3", "Five wrong sign-ins lock the account", ["login", "run-last"], [WRONG_STEP]),
            ("KAN-TC-4", "AUR-201-TC4", "Locked message", ["login", "blocked"], [WRONG_STEP]),
            ("KAN-TC-9", "AUR-202-TC1", "Other story", ["login"], [SIGNIN_STEP]),
        ]

    def folders(self, pid):
        self.calls.append(("GET", "folders"))
        return [{"name": "Aurora", "id": 1, "children": [{"name": "Login", "id": 2, "children": []}]}]

    def folder_cases(self, pid, fid):
        self.calls.append(("POST", "search"))
        assert fid == 2
        return [{"id": f"q{k}", "key": k, "summary": s, "description": f"Test ID: {t}\nGoal: x",
                 "labels": [{"name": n} for n in labels], "priority": {"name": "High"}, "status": {"name": "To Do"},
                 "version": {"versionNo": 1}, "precondition": "Signed out."}
                for k, t, s, labels, _ in self.cases]

    def test_steps(self, cid, no):
        self.calls.append(("POST", "steps/search"))
        steps = next(st for k, *_rest, st in self.cases if f"q{k}" == cid)
        return [{"seqNo": i, **s} for i, s in enumerate(steps, 1)]


def _cfg(tmp_out, **run):
    base = {"step_timeout_ms": 3000, "auto_recheck": 0}
    base.update(run)
    return load_config(overrides={"llm": {"provider": "fake"}, "run": base}).with_paths(out=str(tmp_out))


def _llm(cfg, *scripts):
    """Answers like the model: case and source_hash copied from the prompt, then the next script."""
    todo = list(scripts)

    def answer(messages):
        text = " ".join(m["content"] for m in messages)
        case = re.search(r'"case": "([^"]+)"', text).group(1)
        h = re.search(r'"source_hash": "([0-9a-f]+)"', text).group(1)
        return json.dumps({"case": case, "source_hash": h, "actions": todo.pop(0)})
    return LLMClient(cfg, FakeAdapter().responder("translate", answer))


def _dry(tmp_out, **run):
    cfg = _cfg(tmp_out, **run)
    q = FakeQMetry()
    llm = _llm(cfg, SIGN_IN, WRONG, FIVE_WRONG, WRONG)
    run_dir, code = Q.dry_run(cfg, "KAN-4", ["Aurora", "Login"], qclient=q, llm=llm, log=lambda *a: None)
    return cfg, q, run_dir, code


# ---- reading QMetry -----------------------------------------------------------------------------
def test_fetch_reads_only_and_keeps_the_story(tmp_out):
    cfg = _cfg(tmp_out)
    q = FakeQMetry()
    cases, info = Q.fetch_cases(cfg, "KAN-4", ["Aurora", "Login"], client=q, log=lambda *a: None)
    assert [c["id"] for c in cases] == ["KAN-TC-1", "KAN-TC-2", "KAN-TC-3", "KAN-TC-4"]
    assert info["other_story"] == ["KAN-TC-9"]
    c = cases[0]
    assert c["test_id"] == "AUR-201-TC1" and c["labels"] == ["login"] and c["priority"] == "High"
    assert c["steps"] == [{"step_no": 1, "step_description": "Sign in.",
                           "input_data": "Email: TEST_USER\nPassword: TEST_PASSWORD", "expected_outcome": "Home opens."}]
    assert c["page_model"]["page"] == "login" and "page_doc" in c["page_model"]
    assert all(m == "GET" or p.endswith("search") for m, p in q.calls)


def test_fetch_refuses_a_writing_client_and_a_missing_folder(tmp_out):
    cfg = _cfg(tmp_out)
    w = FakeQMetry()
    w.allow_writes = True
    with pytest.raises(QMetryError):
        Q.fetch_cases(cfg, "KAN-4", ["Aurora", "Login"], client=w, log=lambda *a: None)
    with pytest.raises(QMetryError):
        Q.fetch_cases(cfg, "KAN-4", ["Aurora", "Nope"], client=FakeQMetry(), log=lambda *a: None)


def test_count_wrong_signins():
    assert Q.count_wrong_signins({"actions": SIGN_IN}) == 0
    assert Q.count_wrong_signins({"actions": WRONG}) == 1
    assert Q.count_wrong_signins({"actions": FIVE_WRONG}) == 5
    assert Q.count_wrong_signins({"actions": WRONG + SIGN_IN[1:4] + WRONG[1:4]}) == 1   # correct one resets
    empty = [{"step": 1, "do": "click", "role": "button", "name": "Sign in"}]
    assert Q.count_wrong_signins({"actions": empty}) == 0                               # refused on the page
    upper = [dict(a, value="$TEST_USER:upper") if a.get("label") == "Email" else a for a in SIGN_IN]
    assert Q.count_wrong_signins({"actions": upper}) == 0                               # email is case-insensitive


# ---- dry run ------------------------------------------------------------------------------------
def test_dry_run_writes_scripts_and_plan_without_running(tmp_out):
    cfg, q, run_dir, code = _dry(tmp_out)
    assert run_dir.parent == tmp_out / "runs" / "KAN-4"
    plan = json.loads((run_dir / "plan.json").read_text(encoding="utf-8"))
    dec = {e["key"]: e["decision"] for e in plan["cases"]}
    assert dec["KAN-TC-1"] == "Run" and dec["KAN-TC-2"] == "Run"
    assert dec["KAN-TC-3"].startswith("Skipped: needs 5 wrong sign-ins")
    assert dec["KAN-TC-4"].startswith("Blocked")
    assert plan["code"] == code and plan["approved"] is None
    for k in ("KAN-TC-1", "KAN-TC-2", "KAN-TC-3", "KAN-TC-4"):
        assert (run_dir / "scripts" / f"{k}.json").exists()
        py = (run_dir / "scripts" / f"{k}.py").read_text(encoding="utf-8")
        compile(py, k, "exec")
        assert "rerun_script" in py
    md = (run_dir / "PLAN.md").read_text(encoding="utf-8")
    assert "KAN-TC-1" in md and "type '$TEST_USER' into \"Email\"" in md and code in md
    assert (run_dir / "translate-trace.jsonl").exists()
    assert not (run_dir / "results.json").exists()


# ---- live run (local fixture site) --------------------------------------------------------------
pw_sync = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def site():
    from testcase_gen.tests.fixtures.site.server import serve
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
    assert s.approve_count == 0
    clear_secrets()


def test_live_run_refuses_a_wrong_code_or_a_changed_case(env, tmp_out, browser):
    cfg, q, run_dir, code = _dry(tmp_out)
    out = []
    assert Q.live_run(cfg, "KAN-4", run_dir, "nope", qclient=q, browser=browser, log=out.append) == 2
    assert "does not match" in out[-1]
    changed = FakeQMetry()
    changed.cases[0] = changed.cases[0][:4] + ([WRONG_STEP],)
    assert Q.live_run(cfg, "KAN-4", run_dir, code, qclient=changed, browser=browser, log=out.append) == 2
    assert "changed since the dry run" in out[-1] and "KAN-TC-1" in out[-1]
    assert env[1].state["login_ok"] == 0


def test_live_run_runs_approved_plan_and_keeps_results_local(env, tmp_out, browser):
    url, s = env
    cfg, q, run_dir, code = _dry(tmp_out)
    out = []
    rc = Q.live_run(cfg, "KAN-4", run_dir, code, qclient=q, browser=browser, log=out.append)
    assert rc == 0, out
    text = "\n".join(out)
    assert "[1/2] KAN-TC-1" in text and "step 1: Sign in." in text and "=> Pass" in text
    assert "Nothing was sent to QMetry." in text
    full = {r["test_id"]: r for r in json.loads((run_dir / "results.json").read_text(encoding="utf-8"))}
    rows = {k: r["result"] for k, r in full.items()}
    # the fixture site has the known defect: it shows "Login failed" instead of "Invalid email or password"
    assert rows["KAN-TC-1"] == "Pass" and rows["KAN-TC-2"] == "Fail"
    assert full["KAN-TC-2"]["failed_at_step"] == 1 and "Login failed" in full["KAN-TC-2"]["actual"]
    assert (run_dir / full["KAN-TC-2"]["screenshot"]).exists()
    assert "=> Fail (step 1)" in text
    assert rows["KAN-TC-3"] == "Skipped" and rows["KAN-TC-4"] == "Blocked"
    for f in ("results.xlsx", "results-summary.md", "REPORT.md"):
        assert (run_dir / f).exists()
    tr = run_dir / "traces" / "KAN-TC-1.zip"
    assert tr.exists()
    with zipfile.ZipFile(tr) as z:
        blob = b"".join(z.read(i) for i in z.infolist())
    assert s.password.encode() not in blob and s.user.encode() not in blob
    for p in run_dir.rglob("*"):
        if p.is_file() and p.suffix in (".json", ".md", ".py", ".jsonl"):
            t = p.read_text(encoding="utf-8")
            assert s.password not in t and s.user not in t and url not in t, p
    assert json.loads((run_dir / "plan.json").read_text(encoding="utf-8"))["approved"]["code"] == code
    assert all(m == "GET" or p.endswith("search") for m, p in q.calls)
    report = (run_dir / "REPORT.md").read_text(encoding="utf-8")
    assert "| KAN-TC-1 | AUR-201-TC1 |" in report and "[trace](traces/KAN-TC-1.zip)" in report


def test_rerun_needs_an_approved_plan(env, tmp_out, browser):
    cfg, q, run_dir, code = _dry(tmp_out)
    out = []
    script = run_dir / "scripts" / "KAN-TC-1.json"
    assert Q.rerun_script(script, cfg=cfg, browser=browser, log=out.append) == 2
    assert "never approved" in out[-1]
    assert Q.live_run(cfg, "KAN-4", run_dir, code, qclient=q, browser=browser, log=out.append) == 0
    assert Q.rerun_script(script, cfg=cfg, browser=browser, log=out.append) == 0
    reruns = list((run_dir / "reruns").iterdir())
    assert len(reruns) == 1
    rows = json.loads((reruns[0] / "results.json").read_text(encoding="utf-8"))
    assert [(r["test_id"], r["result"]) for r in rows] == [("KAN-TC-1", "Pass")]


def test_redact_keeps_example_addresses_only_when_asked():
    from testcase_gen.agent.trace import redact, register_secret
    register_secret("TEST_USER", "real.person@corp-mail.io")
    try:
        t = "type unknown@example.com, placeholder you@example.com, login real.person@corp-mail.io, x@other.org"
        assert redact(t) == ("type [EMAIL], placeholder [EMAIL], login [REDACTED:TEST_USER], [EMAIL]")
        assert redact(t, keep_examples=True) == ("type unknown@example.com, placeholder you@example.com, "
                                                 "login [REDACTED:TEST_USER], [EMAIL]")
    finally:
        clear_secrets()


def test_case_stopped_at_a_manual_step_is_not_reported_as_pass(env, tmp_out, browser):
    from testcase_gen.runner import run_cases as RC
    cfg = _cfg(tmp_out, allowed_hosts=["127.0.0.1"], manual_stop_result="Not finished")
    case = {"id": "KAN-TC-1", "story": "KAN-4", "summary": "s", "labels": [],
            "steps": [{"step_no": 1, "step_description": "Sign in.", "input_data": "TEST_USER / TEST_PASSWORD",
                       "expected_outcome": "Home opens."},
                      {"step_no": 2, "step_description": "Wait a working day.", "input_data": "",
                       "expected_outcome": "Session expired."}]}
    script = {"case": "KAN-TC-1", "source_hash": "x", "actions": SIGN_IN + [{"step": 2, "manual": True, "why": "needs a day"}]}
    seen = []
    res, code = RC.run_all([case], {"KAN-TC-1": script}, cfg, tmp_out / "r", browser=browser,
                           progress=lambda ev, **kw: seen.append((ev, kw.get("result"))))
    assert code == 0 and res[0]["result"] == "Not finished" and "Steps before step 2 passed" in res[0]["notes"]
    assert ("case_end", "Not finished") in seen


def test_known_script_problems_are_flagged_in_the_report(env, tmp_out, browser):
    cfg, q, run_dir, code = _dry(tmp_out)
    (run_dir / "script-problems.json").write_text(json.dumps({"KAN-TC-1": "checks the wrong thing"}),
                                                  encoding="utf-8")
    out = []
    assert Q.live_run(cfg, "KAN-4", run_dir, code, qclient=q, browser=browser, log=out.append) == 0
    assert any("KAN-TC-1" in line and "known script problems" in line for line in out)
    assert any("=> Pass" in line and "script problem" in line for line in out)
    rep = (run_dir / "REPORT.md").read_text(encoding="utf-8")
    assert "| Pass ⚠ script problem |" in rep and "**KAN-TC-1** (result: Pass): checks the wrong thing" in rep


def _two_cases():
    mk = lambda k: {"id": k, "story": "KAN-4", "summary": k, "labels": [],  # noqa: E731
                    "steps": [{"step_no": 1, "step_description": "Sign in.", "input_data": "TEST_USER / TEST_PASSWORD",
                               "expected_outcome": "Home opens."}]}
    saving = SIGN_IN + [{"step": 1, "do": "note_value", "label": "Override", "row": "#1", "name": "A"}]
    return [mk("KAN-TC-1"), mk("KAN-TC-2")], {"KAN-TC-1": {"case": "KAN-TC-1", "source_hash": "x", "actions": saving},
                                              "KAN-TC-2": {"case": "KAN-TC-2", "source_hash": "x", "actions": SIGN_IN}}


def test_failed_data_snapshot_blocks_that_case_and_the_run_goes_on(env, tmp_out, browser, monkeypatch):
    from playwright.sync_api import Error as PWError
    from testcase_gen.runner import restore as R
    from testcase_gen.runner import run_cases as RC

    def boom(*a, **k):
        raise PWError("Timeout 15000ms exceeded.")
    monkeypatch.setattr(R, "snapshot", boom)
    cases, scripts = _two_cases()
    cfg = _cfg(tmp_out, allowed_hosts=["127.0.0.1"])
    res, code = RC.run_all(cases, scripts, cfg, tmp_out / "r", browser=browser)
    assert [(r["test_id"], r["result"]) for r in res] == [("KAN-TC-1", "Blocked"), ("KAN-TC-2", "Pass")]
    assert code == 0 and "snapshot" in res[0]["notes"]


def test_unexpected_error_keeps_results_and_marks_the_rest(env, tmp_out, browser, monkeypatch):
    from testcase_gen.runner import run_cases as RC
    real = RC._attempt
    calls = []

    def flaky(*a, **k):
        calls.append(1)
        if len(calls) == 2:
            raise ValueError("something odd")
        return real(*a, **k)
    monkeypatch.setattr(RC, "_attempt", flaky)
    cases, scripts = _two_cases()
    scripts["KAN-TC-1"] = scripts["KAN-TC-2"] | {"case": "KAN-TC-1"}
    cases.append(dict(cases[1], id="KAN-TC-3"))
    scripts["KAN-TC-3"] = scripts["KAN-TC-2"] | {"case": "KAN-TC-3"}
    res, code = RC.run_all(cases, scripts, _cfg(tmp_out, allowed_hosts=["127.0.0.1"]), tmp_out / "r", browser=browser)
    assert code == 2
    assert [(r["test_id"], r["result"]) for r in res] == [
        ("KAN-TC-1", "Pass"), ("KAN-TC-2", "Not finished"), ("KAN-TC-3", "Not finished")]
    assert (tmp_out / "r" / "run-meta.json").exists()


def test_secret_scan_ignores_a_login_that_is_ordinary_page_text(tmp_path):
    from testcase_gen.agent.trace import register_secret
    register_secret("TEST_USER", "admin")
    register_secret("TEST_PASSWORD", "S3cret-Pass!")
    try:
        (tmp_path / "REPORT.md").write_text("Access is provisioned by your workspace admin.", encoding="utf-8")
        (tmp_path / "leak.json").write_text('{"pw": "S3cret-Pass!"}', encoding="utf-8")
        gone = Q.scan_for_secrets(tmp_path, "Footer: Access is provisioned by your workspace admin.")
        assert [p.name for p in gone] == ["leak.json"] and (tmp_path / "REPORT.md").exists()
    finally:
        clear_secrets()


SLOW_LOGIN = """<!doctype html><html><body><div id=app>Loading Aurora...</div><script>
setTimeout(() => { document.getElementById('app').innerHTML =
  '<h1>Sign in</h1><label for=e>Email</label><input id=e><label for=p>Password</label><input id=p type=password>'
  + '<button>Sign in</button>'; }, 1500);</script></body></html>"""


def _slow_page(browser, cfg):
    from testcase_gen.runner.guard import Guard
    ctx = browser.new_context()
    g = Guard(cfg, ctx).install()
    ctx.route("**/login?slow=1", lambda route: route.fulfill(status=200, content_type="text/html", body=SLOW_LOGIN))
    return ctx, g


def test_slow_page_gets_time_to_load_before_the_first_check(env, tmp_out, browser):
    from testcase_gen.runner import run_cases as RC
    script = {"case": "KAN-TC-1", "actions": [{"step": 1, "do": "goto", "target": "/login?slow=1"},
                                              {"step": 1, "do": "expect_visible", "label": "Email"}]}
    case = {"id": "KAN-TC-1", "steps": [{"step_no": 1, "step_description": "Open.", "expected_outcome": "Form."}]}
    for wait, failed in ((0, True), (8000, False)):
        cfg = _cfg(tmp_out, allowed_hosts=["127.0.0.1"], step_timeout_ms=500, page_load_timeout_ms=wait)
        ctx, g = _slow_page(browser, cfg)
        try:
            sr = RC.run_case(ctx.new_page(), script, g, cfg, case=case, base_url=env[0])
        finally:
            ctx.close()
        assert sr.failed is failed, (wait, sr.error)


def test_empty_email_submit_is_not_sent_and_not_counted(env, tmp_out, browser):
    from testcase_gen.runner import run_cases as RC
    from testcase_gen.runner.guard import Guard
    cfg = _cfg(tmp_out, allowed_hosts=["127.0.0.1"])
    ctx = browser.new_context()
    g = Guard(cfg, ctx).install()
    try:
        for email in ("", "   "):
            actions = [{"step": 1, "do": "goto", "target": "/login"},
                       {"step": 1, "do": "fill", "label": "Email", "value": email},
                       {"step": 1, "do": "fill", "label": "Password", "value": "$TEST_PASSWORD"},
                       {"step": 1, "do": "press", "label": "Password", "key": "Enter"}]
            RC.run_case(ctx.new_page(), {"case": "c", "actions": actions}, g, cfg, base_url=env[0])
    finally:
        ctx.close()
    assert g.wrong_in_a_row == 0 and g.max_seen == 0
    assert [e["reason"] for e in g.log if e["event"] == "signin_not_sent"] == ["empty email", "empty email"]
    assert env[1].state.get("login_fail", 0) == 0


def test_reset_sign_in_waits_signin_timeout(env, tmp_out, monkeypatch):
    from testcase_gen.runner import run_cases as RC
    seen = {}

    def fake_run_case(page, script, guard, cfg, **kw):
        seen["script"] = script
        return RC.StepResults("correct-sign-in")
    monkeypatch.setattr(RC, "run_case", fake_run_case)

    class Ctx:
        def new_page(self):
            return None
    cfg = _cfg(tmp_out, allowed_hosts=["127.0.0.1"], signin_timeout_ms=45000)
    from testcase_gen.runner.guard import Guard
    RC.correct_signin(Ctx(), Guard(cfg), cfg, env[0])
    waits = [a for a in seen["script"]["actions"] if a["do"] == "wait_for_text"]
    assert waits and all(a["timeout_ms"] == 45000 for a in waits)
