"""Case runner: execute validated action scripts under the Guard, restore data, classify, recheck.

Playwright sync API. Locators only by label / role / text (scripts carry no CSS). `$NAME` tokens are
resolved through `config.secret` at fill time only; values never reach scripts, logs or results.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from testcase_gen.agent.trace import redact, redact_obj
from testcase_gen.runner import restore as R
from testcase_gen.runner.guard import Guard, SafetyAbort
from testcase_gen.runner.load_filter import skip_entry
from testcase_gen.runner.translate import REPEAT_RE, SECRET_RE, validate

LOGIN_DEFAULTS = {
    "path": "/login",
    "email_label": "Email",
    "password_label": "Password",
    "submit": "Sign in",
    "home_text": "Home",
}
THROTTLE = {  # DevTools presets
    "slow 3g": {"latency": 2000, "downloadThroughput": 500 * 1000 / 8 * 0.8, "uploadThroughput": 500 * 1000 / 8 * 0.8},
    "fast 3g": {"latency": 562.5, "downloadThroughput": 1.6 * 1000 * 1000 / 8 * 0.9,
                "uploadThroughput": 750 * 1000 / 8 * 0.9},
}
LAST_RUN: dict = {}


@dataclass
class StepResults:
    case_id: str
    steps: dict = field(default_factory=dict)           # step no -> {"ok": bool}
    failed_at_step: int | None = None
    expected: str | None = None
    actual: str | None = None
    screenshot: str | None = None
    manual_at: int | None = None
    manual_why: str | None = None
    error: str | None = None
    not_finished: bool = False
    notes: list = field(default_factory=list)

    @property
    def failed(self) -> bool:
        return self.failed_at_step is not None


class StepFailure(Exception):
    def __init__(self, actual: str):
        super().__init__(actual)
        self.actual = actual


# ---- helpers ---------------------------------------------------------------------------------
def _timeout(cfg) -> int:
    return int(cfg.run.get("step_timeout_ms", 15000) or 15000)


def resolve_value(value, cfg):
    """Expand $REPEAT(..) and $TEST_USER/$TEST_PASSWORD[:mod] (secrets read only here)."""
    if not isinstance(value, str):
        return value
    from testcase_gen.agent.config import secret
    v = REPEAT_RE.sub(lambda m: m.group(1) * int(m.group(2)), value)

    def sec(m):
        s = secret(m.group(1), cfg)
        mod = m.group(2)
        return s.upper() if mod == "upper" else s.lower() if mod == "lower" else s.swapcase() if mod == "swapcase" else s
    return SECRET_RE.sub(sec, v)


def join_url(base_url: str, target: str | None) -> str:
    t = (target or "").strip()
    if t.startswith("$AURORA_URL"):
        t = t[len("$AURORA_URL"):]
    if t.upper().startswith("AURORA_URL"):
        t = t[len("AURORA_URL"):]
    return base_url.rstrip("/") + "/" + t.lstrip("/")


def _expected_for(case: dict | None, step: int | None) -> str | None:
    for s in (case or {}).get("steps", []):
        if s.get("step_no") == step:
            return s.get("expected_outcome") or None
    return None


def _norm(s) -> str:
    return " ".join(str(s or "").split()).lower()


def known_defect_text(case: dict) -> str | None:
    kde = case.get("known_defect_expect")
    if kde:
        return kde
    m = re.search(r'shows?\s+"([^"]+)"\s+instead', case.get("description") or "")
    return m.group(1) if m else None


# ---- one case --------------------------------------------------------------------------------
def _page_load_ms(cfg) -> int:
    return int(cfg.run.get("page_load_timeout_ms", 0) or 0)


def _step_text(case: dict | None, step: int | None) -> str | None:
    for s in (case or {}).get("steps", []):
        if s.get("step_no") == step:
            return s.get("step_description") or None
    return None


class _CaseRun:
    def __init__(self, page, script, guard: Guard, cfg, case, notebook, base_url, out_dir, progress=None):
        self.progress = progress
        self.page, self.script, self.guard, self.cfg = page, script, guard, cfg
        self.case = case or {}
        self.case_id = script.get("case") or self.case.get("id", "case")
        self.nb = notebook if notebook is not None else R.NoteBook()
        self.base_url = base_url
        self.out_dir = Path(out_dir) if out_dir else None
        self.timeout = _timeout(cfg)
        self.creds: dict = {}
        self.row_keys: dict = {}
        self.window: str | None = None
        self.sr = StepResults(self.case_id)

    # locating
    def _base(self) -> str:
        if not self.base_url:
            from testcase_gen.agent.config import secret
            self.base_url = secret("AURORA_URL", self.cfg)
        return self.base_url

    def _row(self, spec: str):
        p = self.page
        if spec.startswith("#") and spec[1:].isdigit():
            return R.data_rows(p).nth(int(spec[1:]) - 1)
        if spec.startswith("@"):
            key = self.row_keys.get(spec[1:])
            if key is None:
                e = self.nb.get(spec[1:], self.case_id)
                key = e["row_key"] if e else spec[1:]
            return R.find_row(p, key)
        return R.data_rows(p).filter(has_text=spec).first

    def _locate(self, a: dict):
        scope = self._row(a["row"]) if a.get("row") else self.page
        role, name, label, text, target = (a.get(k) for k in ("role", "name", "label", "text", "target"))
        if role:
            nm = name or text or target
            return (scope.get_by_role(role, name=nm) if nm else scope.get_by_role(role)).first
        if label:
            return scope.get_by_label(label).or_(scope.get_by_placeholder(label)).first
        if text:
            return scope.get_by_text(text).first
        if name or target:
            t = name or target
            return (scope.get_by_role("button", name=t).or_(scope.get_by_role("link", name=t))
                    .or_(scope.get_by_label(t)).or_(scope.get_by_placeholder(t)).or_(scope.get_by_text(t))).first
        raise StepFailure("the script action names no element")

    # sign-in tracking
    def _login_field(self, a: dict) -> str | None:
        lab = _norm(a.get("label") or a.get("name") or a.get("target"))
        if lab == _norm(LOGIN_DEFAULTS["email_label"]):
            return "email"
        if lab == _norm(LOGIN_DEFAULTS["password_label"]):
            return "password"
        return None

    def _is_submit(self, a: dict) -> bool:
        verb = a.get("do")
        if verb == "click":
            return any(_norm(a.get(k)) == _norm(LOGIN_DEFAULTS["submit"]) for k in ("name", "text", "target", "label"))
        if verb == "press" and str(a.get("key", "")).lower() == "enter":
            return bool(self._login_field(a)) or (not any(a.get(k) for k in ("label", "role", "text", "target"))
                                                  and bool(self.creds))
        return False

    def _before_submit(self) -> None:
        email, pw = self.creds.get("email", ""), self.creds.get("password", "")
        self.creds = {}
        if not email.strip() or not pw:
            # The page refuses an empty (or spaces-only) email or an empty password with "Email and
            # password are required." and sends nothing, so the server's counter does not move.
            self.guard.record_not_sent("empty email" if not email.strip() else "empty password")
            return
        from testcase_gen.agent.config import MissingSecret, secret
        try:
            ok = (email.strip().lower() == secret("TEST_USER", self.cfg).strip().lower()
                  and pw == secret("TEST_PASSWORD", self.cfg))
        except MissingSecret:
            ok = False
        self.guard.record_signin(ok)

    def _wait_page_ready(self) -> None:
        """Wait (up to run.page_load_timeout_ms) until the loading spinner is gone and, on the Sign in
        page, the Email box is shown. A page still not ready is left to the step's own check to report."""
        from playwright.sync_api import Error as PWError
        from playwright.sync_api import expect
        t = _page_load_ms(self.cfg)
        if not t:
            return
        p = self.page
        try:
            loading = self.cfg.run.get("loading_text")
            if loading:
                expect(p.get_by_text(loading)).to_have_count(0, timeout=t)
            signin = p.get_by_role("heading", name=LOGIN_DEFAULTS["submit"])
            if LOGIN_DEFAULTS["path"] in p.url or signin.count():
                p.get_by_label(LOGIN_DEFAULTS["email_label"]).first.wait_for(state="visible", timeout=t)
        except (PWError, AssertionError):
            pass

    # failure evidence
    def _actual_text(self) -> str:
        try:
            alerts = self.page.get_by_role("alert").filter(visible=True)
            texts = [" ".join(t.split()) for t in alerts.all_inner_texts() if t.strip()]
            if texts:
                return "The page showed " + "; ".join(f'"{t}"' for t in texts[:3]) + "."
            body = " ".join(self.page.locator("body").inner_text(timeout=2000).split())
            return f"Page text: {body[:300]}"
        except Exception as e:  # noqa: BLE001
            return f"(page text not readable: {type(e).__name__})"

    def _screenshot(self, step: int) -> str | None:
        if not self.out_dir or not self.cfg.run.get("screenshot_on_fail", True):
            return None
        rel = f"screenshots/{self.case_id}-step{step}.png"
        path = self.out_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        mask = []
        for sel in self.cfg.run.get("mask_selectors") or []:
            mask += [self.page.get_by_label(sel), self.page.get_by_placeholder(sel)]
        try:
            self.page.screenshot(path=str(path), mask=mask, timeout=self.timeout)
        except Exception:  # noqa: BLE001
            return None
        return rel

    # verbs
    def _visible_text(self, scope, text):
        return scope.get_by_text(text).filter(visible=True)

    def _scope(self, where):
        if not where or _norm(where) in ("page", "body"):
            return self.page.locator("body")
        return self._locate({"target": where})

    def do(self, a: dict) -> None:
        from playwright.sync_api import expect
        p, verb, t = self.page, a.get("do"), int(a.get("timeout_ms") or self.timeout)
        absent = _norm(a.get("value")) in ("absent", "hidden", "not shown")
        if verb == "goto":
            url = join_url(self._base(), a.get("target"))
            self.guard.check_host(url)
            p.goto(url, timeout=max(t, _page_load_ms(self.cfg)))
            self._wait_page_ready()
        elif verb in ("click", "check", "uncheck"):
            loc = self._locate(a)
            self.guard.check_text(*(a.get(k) for k in ("name", "text", "target", "label", "role")))
            if verb == "click" and self._is_submit(a):
                self._before_submit()
            self.guard.before_click(loc)
            if verb == "click":
                loc.click(timeout=t)
            elif verb == "check":
                loc.check(timeout=t)
            else:
                loc.uncheck(timeout=t)
            nm = a.get("name") or a.get("text") or a.get("target")
            if nm in R.SNAPSHOT_DEFAULTS["windows"]:
                self.window = nm
        elif verb == "fill":
            loc = self._locate(a)
            val = resolve_value(a.get("value", ""), self.cfg)
            val = "" if val is None else str(val)
            lf = self._login_field(a)
            if lf:
                self.creds[lf] = val
            loc.fill(val, timeout=t)
        elif verb == "select":
            loc = self._locate(a)
            val = str(resolve_value(a.get("value", ""), self.cfg))
            try:
                loc.select_option(label=val, timeout=t)
            except Exception:  # noqa: BLE001
                loc.select_option(val, timeout=t)
        elif verb == "press":
            key = str(a.get("key") or "")
            if self._is_submit(a):
                self._before_submit()
            if any(a.get(k) for k in ("label", "role", "text", "target", "name")):
                self._locate(a).press(key, timeout=t)
            else:
                p.keyboard.press(key)
        elif verb == "wait_for_text":
            self._visible_text(p.locator("body"), a.get("text", "")).first.wait_for(state="visible", timeout=t)
        elif verb == "expect_text":
            loc = self._visible_text(self._scope(a.get("where")), a.get("text", ""))
            if absent:
                expect(loc).to_have_count(0, timeout=t)
            else:
                expect(loc.first).to_be_visible(timeout=t)
        elif verb == "expect_visible":
            loc = self._locate(a)
            expect(loc).to_be_hidden(timeout=t) if absent else expect(loc).to_be_visible(timeout=t)
        elif verb == "expect_disabled":
            loc = self._locate(a)
            if _norm(a.get("value")) == "enabled":
                expect(loc).to_be_enabled(timeout=t)
            else:
                expect(loc).to_be_disabled(timeout=t)
        elif verb == "note_value":
            row = self._row(a.get("row") or "#1")
            row.wait_for(timeout=t)
            key = R.row_key(row)
            box = row.get_by_label(a.get("label") or "Override", exact=True).first
            kind = "checked" if box.evaluate("e => e.type") in ("checkbox", "radio") else "value"
            value = box.is_checked() if kind == "checked" else box.input_value(timeout=t)
            name = a.get("name") or a.get("label") or "A"
            self.row_keys[name] = key
            self.nb.note(self.case_id, name, a.get("label") or "Override", value, key,
                         a.get("window") or self.window, kind)
        elif verb == "restore_value":
            name = a.get("name") or (a.get("row") or "@A").lstrip("@")
            e = self.nb.get(name, self.case_id, a.get("label")) or self.nb.get(name, self.case_id)
            if e is None:
                raise StepFailure(f"nothing was noted under {name!r}")
            R.write_field(self._row(a.get("row") or f"@{name}"), e["label"], e["value"], e["kind"], t)
        elif verb == "set_viewport":
            v = a.get("value")
            nums = [int(x) for x in (v if isinstance(v, list) else re.findall(r"\d+", str(v)))]
            vw = list(self.cfg.run.get("viewport") or [1440, 900])
            p.set_viewport_size({"width": nums[0] if nums else vw[0], "height": nums[1] if len(nums) > 1 else vw[1]})
        elif verb == "throttle":
            preset = _norm(a.get("value"))
            cdp = p.context.new_cdp_session(p)
            cdp.send("Network.enable")
            cond = THROTTLE.get(preset, {"latency": 0, "downloadThroughput": -1, "uploadThroughput": -1})
            cdp.send("Network.emulateNetworkConditions", {"offline": False, **cond})
        elif verb == "reload":
            p.reload(timeout=t)
        else:
            raise StepFailure(f"verb {verb!r} is not supported")

    def run(self) -> StepResults:
        from playwright.sync_api import Error as PWError
        sr = self.sr
        R._track(self.page)
        for a in self.script.get("actions", []):
            step = int(a.get("step") or 0)
            if self.progress and step and step not in sr.steps and not a.get("manual"):
                self.progress("step", case_id=self.case_id, step=step,
                              text=redact(_step_text(self.case, step) or ""))
            if a.get("manual"):
                sr.manual_at, sr.manual_why = step, a.get("why") or "manual step"
                sr.notes.append(f"Step {step} not run (manual): {sr.manual_why}")
                break
            self.guard.raise_if_aborted()
            sr.steps.setdefault(step, {"ok": True})
            try:
                self.do(a)
            except SafetyAbort:
                raise
            except (StepFailure, AssertionError, PWError) as e:
                self.guard.raise_if_aborted()
                sr.steps[step]["ok"] = False
                sr.failed_at_step = step
                sr.expected = _expected_for(self.case, step)
                sr.actual = redact(e.actual if isinstance(e, StepFailure) else self._actual_text())
                sr.error = redact(f"{a.get('do')}: {type(e).__name__}: {str(e).splitlines()[0][:200] if str(e) else ''}")
                sr.screenshot = self._screenshot(step)
                break
            self.guard.raise_if_aborted()
        return sr


def run_case(page, script: dict, guard: Guard, cfg, *, case: dict | None = None, notebook=None,
             base_url: str | None = None, out_dir=None, progress=None) -> StepResults:
    """Run one action script on `page`. Raises SafetyAbort; step failures are recorded, not raised."""
    return _CaseRun(page, script, guard, cfg, case, notebook, base_url, out_dir, progress).run()


# ---- classification --------------------------------------------------------------------------
def classify(case: dict, step_results) -> str:
    """One of the 7 run_result values (spec 04 §4)."""
    sr = step_results
    get = (lambda k: sr.get(k)) if isinstance(sr, dict) else (lambda k: getattr(sr, k, None))
    labels = set(case.get("labels") or [])
    if "blocked" in labels:
        return "Blocked"
    if get("not_finished"):
        return "Not finished"
    if get("skipped"):
        return "Skipped"
    if get("failed_at_step") is None:
        return "Pass"
    if "needs-confirmation" in labels:
        return "Failed (needs confirmation)"
    if "known-defect" in labels:
        kde = known_defect_text(case)
        if kde and _norm(kde) in _norm(get("actual")):
            return "Failed (known defect)"
    return "Fail"


# ---- whole run -------------------------------------------------------------------------------
def correct_signin(context, guard: Guard, cfg, base_url: str) -> None:
    """One correct sign-in (resets the server's wrong-attempt counter)."""
    page = context.new_page()
    wait = int(cfg.run.get("signin_timeout_ms", 0) or 0) or _timeout(cfg)
    script = {"case": "correct-sign-in", "actions": [
        {"step": 1, "do": "goto", "target": LOGIN_DEFAULTS["path"]},
        {"step": 1, "do": "fill", "label": LOGIN_DEFAULTS["email_label"], "value": "$TEST_USER", "timeout_ms": wait},
        {"step": 1, "do": "fill", "label": LOGIN_DEFAULTS["password_label"], "value": "$TEST_PASSWORD"},
        {"step": 1, "do": "click", "role": "button", "name": LOGIN_DEFAULTS["submit"]},
        {"step": 1, "do": "wait_for_text", "text": LOGIN_DEFAULTS["home_text"], "timeout_ms": wait},
    ]}
    sr = run_case(page, script, guard, cfg, base_url=base_url)
    if sr.failed:
        raise SafetyAbort("the correct sign-in after a wrong sign-in failed; stopping to protect the account")
    guard.reset_after_correct()


def _new_context(browser, guard: Guard, cfg):
    vw = list(cfg.run.get("viewport") or [1440, 900])
    ctx = browser.new_context(viewport={"width": int(vw[0]), "height": int(vw[1])})
    guard.install(ctx)
    return ctx


def _signed_in_page(browser, guard, cfg, base_url, path):
    ctx = _new_context(browser, guard, cfg)
    correct_signin(ctx, guard, cfg, base_url)
    page = ctx.pages[-1]
    url = join_url(base_url, path)
    guard.check_host(url)
    page.goto(url)
    return ctx, page


def _saves(case: dict, script: dict) -> bool:
    return bool(case.get("saves_data")) or any(a.get("do") in ("note_value", "restore_value")
                                               for a in script.get("actions", []))


def _secret_variants() -> list[str]:
    """Registered secret values plus the forms a script or a trace may hold them in."""
    from testcase_gen.agent.trace import _SECRETS
    out = set()
    for v in _SECRETS.values():
        if v and len(v) >= 4:
            out |= {v, v.upper(), v.lower(), v.swapcase(), json.dumps(v)[1:-1]}
    return sorted(out, key=len, reverse=True)


def redact_zip(path: Path) -> bool:
    """Redact every text member of a Playwright trace zip in place. Returns True when no secret is left;
    otherwise the file is deleted (a trace is evidence, never worth leaking a secret for)."""
    import zipfile
    variants = _secret_variants()
    tmp = path.with_suffix(".tmp")
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                zout.writestr(info, data)
                continue
            text = redact(text)
            for v in variants:
                text = text.replace(v, "[REDACTED]")
            zout.writestr(info, text.encode("utf-8"))
    tmp.replace(path)
    blob = b""
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            blob += z.read(info.filename)
    if any(v.encode("utf-8") in blob for v in variants):
        path.unlink()
        return False
    return True


def _trace_path(out_dir: Path, case_id: str) -> Path:
    d = out_dir / "traces"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{case_id}.zip"
    n = 2
    while p.exists():
        p = d / f"{case_id}-attempt{n}.zip"
        n += 1
    return p


def _attempt(browser, case, script, guard, cfg, nb, base_url, out_dir, progress=None):
    """Fresh private context -> run -> restore (when the case noted values). Returns (sr, restore_ok)."""
    ctx = _new_context(browser, guard, cfg)
    tracing = bool(out_dir and cfg.run.get("trace_cases", False))
    if tracing:
        # DOM snapshots, no screen frames: frames would show the email typed in the sign-in box.
        ctx.tracing.start(snapshots=True, screenshots=False, sources=False)
    try:
        page = ctx.new_page()
        sr = run_case(page, script, guard, cfg, case=case, notebook=nb, base_url=base_url, out_dir=out_dir,
                      progress=progress)
        restore_ok = None
        if nb.for_case(case["id"]):
            guard.raise_if_aborted()
            url = join_url(base_url, R.SNAPSHOT_DEFAULTS["path"])
            guard.check_host(url)
            page.goto(url)
            restore_ok = R.restore_and_verify(page, nb, case=case["id"], guard=guard)
            if not restore_ok:
                sr.notes.append("Restore FAILED: " + redact(json.dumps(nb.last_mismatches, default=str))[:300])
            else:
                sr.notes.append("Cleanup: original values put back and checked after reload.")
        return sr, restore_ok
    finally:
        if tracing:
            try:
                tp = _trace_path(Path(out_dir), case["id"])
                ctx.tracing.stop(path=str(tp))
                if not redact_zip(tp):
                    LAST_RUN.setdefault("traces_dropped", []).append(case["id"])
            except Exception:  # noqa: BLE001  a trace is a side output; never mask the case result
                LAST_RUN.setdefault("traces_dropped", []).append(case["id"])
        ctx.close()


def recheck(browser, case, script, guard, cfg, nb, base_url, out_dir, progress=None):
    """One more run on a fresh page for an unexpected Fail. Returns (result, sr, restore_ok)."""
    sr, ok = _attempt(browser, case, script, guard, cfg, nb, base_url, out_dir, progress)
    return classify(case, sr), sr, ok


def _entry(case, result, sr: StepResults | None, restore_ok, notes: list[str]) -> dict:
    e = skip_entry(case, result, None, "; ".join(n for n in notes if n) or None)
    if sr is not None:
        e.update(failed_at_step=sr.failed_at_step, expected=sr.expected, actual=sr.actual, screenshot=sr.screenshot)
    e["restore_ok"] = restore_ok
    return redact_obj(e)


def run_all(cases: list[dict], scripts: dict, cfg, out_dir, *, base_url: str | None = None, browser=None,
            meta: dict | None = None, progress=None) -> tuple[list[dict], int]:
    """Run the filtered run list. Exit code 2 on SafetyAbort or restore failure, else 0.

    `progress(event, **kw)` (optional) is called with "case_start" (case_id, summary, index, total),
    "step" (case_id, step, text), "recheck" (case_id) and "case_end" (case_id, result, failed_at_step).
    `run.slow_mo_ms` slows every browser action; `run.trace_cases` saves a redacted trace per case.

    `meta` (optional dict, also kept in run_cases.LAST_RUN and written to <out_dir>/run-meta.json) gets
    guard_log, guard_counts, data_diffs, snapshot paths, irreversible_run and rechecks for the report.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = meta if meta is not None else {}
    guard = Guard(cfg)
    meta.update(guard_log=guard.log, data_diffs=[], snapshot_before=None, irreversible_run=[], rechecks=[],
                aborted=None)
    LAST_RUN.clear()
    LAST_RUN.update(meta)
    results: list[dict] = []
    exit_code = 0

    def done(entry: dict) -> None:
        results.append(entry)
        if progress:
            progress("case_end", case_id=entry.get("test_id"), result=entry.get("result"),
                     failed_at_step=entry.get("failed_at_step"), notes=entry.get("notes"))

    def rest_not_finished(start: int, why: str):
        for c in cases[start:]:
            results.append(redact_obj(skip_entry(c, "Not finished", f"run aborted: {why}",
                                                 f"Not finished: the run stopped ({why}).")))

    try:
        if not base_url:
            from testcase_gen.agent.config import secret
            base_url = secret("AURORA_URL", cfg)
        guard.check_host(base_url)
    except Exception as e:  # noqa: BLE001  SafetyAbort or MissingSecret
        meta["aborted"] = redact(str(e))
        rest_not_finished(0, redact(str(e)))
        return _finish(results, 2, meta, out_dir)

    pw_cm = None
    if browser is None:
        from playwright.sync_api import sync_playwright
        pw_cm = sync_playwright()
        pw = pw_cm.__enter__()
        browser = pw.chromium.launch(headless=bool(cfg.run.get("headless", True)),
                                     slow_mo=int(cfg.run.get("slow_mo_ms", 0) or 0))
    nb = R.NoteBook()
    before = None
    i = 0
    try:
        for i, c in enumerate(cases):
            if progress:
                progress("case_start", case_id=c["id"], summary=redact(c.get("summary", "")), index=i + 1,
                         total=len(cases))
            script = scripts.get(c["id"])
            errs = validate(script, c, cfg) if script is not None else ["no valid script"]
            if errs:
                done(redact_obj(skip_entry(c, "Skipped", "script invalid",
                                           "Skipped: script invalid: " + "; ".join(errs)[:300])))
                continue
            if _saves(c, script) and before is None:
                from playwright.sync_api import Error as PWError
                ctx, page = _signed_in_page(browser, guard, cfg, base_url, R.SNAPSHOT_DEFAULTS["path"])
                try:
                    path = out_dir / "snapshot-before.json"
                    before = R.snapshot(page, cfg, out_path=path)
                    meta["snapshot_before"] = str(path)
                except PWError as e:
                    # never run a saving case without a record of the data it may change
                    done(redact_obj(skip_entry(c, "Blocked", "no data snapshot",
                                               "Blocked: the script notes/restores values, and the data snapshot "
                                               f"taken before it failed ({type(e).__name__}); not run.")))
                    continue
                finally:
                    ctx.close()
            notes: list[str] = []
            sr, restore_ok = _attempt(browser, c, script, guard, cfg, nb, base_url, out_dir, progress)
            if guard.wrong_in_a_row or c.get("wrong_signins"):
                correct_signin_ctx(browser, guard, cfg, base_url)
            result = classify(c, sr)
            notes += sr.notes
            if restore_ok is False and cfg.run.get("stop_on_restore_failure", True):
                done(_entry(c, result, sr, restore_ok, notes + ["Run stopped: restore failed."]))
                meta["aborted"] = f"restore failed after {c['id']}"
                exit_code = 2
                rest_not_finished(i + 1, f"restore failed after {c['id']}")
                break
            if result == "Fail" and int(cfg.run.get("auto_recheck", 0) or 0) > 0:
                first = f"First run: Fail at step {sr.failed_at_step} ({sr.actual})."
                if progress:
                    progress("recheck", case_id=c["id"])
                result2, sr2, restore_ok2 = recheck(browser, c, script, guard, cfg, nb, base_url, out_dir, progress)
                if guard.wrong_in_a_row or c.get("wrong_signins"):
                    correct_signin_ctx(browser, guard, cfg, base_url)
                notes = sr2.notes + [first, f"Recheck: {result2}."]
                meta["rechecks"].append({"test_id": c["id"], "first": "Fail", "recheck": result2})
                result, sr = result2, sr2
                if restore_ok2 is not None:
                    restore_ok = restore_ok2
                if restore_ok2 is False and cfg.run.get("stop_on_restore_failure", True):
                    done(_entry(c, result, sr, restore_ok, notes + ["Run stopped: restore failed."]))
                    meta["aborted"] = f"restore failed after {c['id']}"
                    exit_code = 2
                    rest_not_finished(i + 1, f"restore failed after {c['id']}")
                    break
            if c.get("irreversible"):
                meta["irreversible_run"].append(c["id"])
            if sr.manual_at and result == "Pass":
                notes.append(f"Steps before step {sr.manual_at} passed.")
                # run.manual_stop_result: what a case that stopped at a manual step counts as (default Pass,
                # the Phase 0 convention); "Not finished" never reports untested steps as passed.
                result = cfg.run.get("manual_stop_result", "Pass") or "Pass"
            done(_entry(c, result, sr, restore_ok, notes))
        else:
            i = len(cases)
        if before is not None and exit_code == 0:
            ctx, page = _signed_in_page(browser, guard, cfg, base_url, R.SNAPSHOT_DEFAULTS["path"])
            try:
                after = R.snapshot(page, cfg, out_path=out_dir / "snapshot-after.json")
            finally:
                ctx.close()
            meta["data_diffs"] = R.final_compare(before, after)
    except SafetyAbort as e:
        exit_code = 2
        meta["aborted"] = redact(str(e))
        done = {r["test_id"] for r in results}
        if i < len(cases) and cases[i]["id"] not in done:
            results.append(redact_obj(skip_entry(cases[i], "Not finished", f"safety abort: {e}",
                                                 f"Not finished: SAFETY ABORT ({e}).")))
        rest_not_finished(i + 1, f"safety abort: {e}")
    except Exception as e:  # noqa: BLE001  unexpected error: keep what ran, report the rest as not finished
        exit_code = 2
        why = redact(f"{type(e).__name__}: {str(e).splitlines()[0][:200] if str(e) else ''}")
        meta["aborted"] = f"unexpected error: {why}"
        done_ids = {r["test_id"] for r in results}
        if i < len(cases) and cases[i]["id"] not in done_ids:
            results.append(redact_obj(skip_entry(cases[i], "Not finished", "runner error",
                                                 f"Not finished: runner error ({why}).")))
        rest_not_finished(i + 1, "runner error")
    finally:
        if pw_cm is not None:
            try:
                browser.close()
            finally:
                pw_cm.__exit__(None, None, None)
    return _finish(results, exit_code, meta, out_dir, guard)


def correct_signin_ctx(browser, guard, cfg, base_url) -> None:
    ctx = _new_context(browser, guard, cfg)
    try:
        correct_signin(ctx, guard, cfg, base_url)
    finally:
        ctx.close()


def _finish(results, exit_code, meta, out_dir: Path, guard: Guard | None = None):
    if guard is not None:
        meta["guard_counts"] = guard.counts()
    meta["exit_code"] = exit_code
    LAST_RUN.clear()
    LAST_RUN.update(meta)
    try:
        (out_dir / "run-meta.json").write_text(json.dumps(redact_obj(meta), indent=1, default=str, ensure_ascii=False),
                                               encoding="utf-8")
    except (OSError, TypeError):
        pass
    return results, exit_code
