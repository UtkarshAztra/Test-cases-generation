"""Run a story's test cases straight from QMetry on the dev site; results stay on this computer.

  testcase-gen run-qmetry --story KAN-4 --folder Aurora/Login --dry-run
      Reads the cases from QMetry (read-only), translates each into an action script and writes
      out/runs/<story>/<YYYYMMDD-HHMMSS>/ with cases.json, scripts/<KEY>.json + <KEY>.py, PLAN.md and
      plan.json (approval code). Nothing opens the dev site.
  testcase-gen run-qmetry --story KAN-4 --run-dir <that folder> --approve <code> [--slow-mo 500] [--headless]
      Re-reads the cases from QMetry and refuses when a case or a script changed since the dry run.
      Then runs the approved scripts in a visible browser with live progress, and writes results.xlsx,
      results.json, results-summary.md, REPORT.md, screenshots/ and traces/ into the same folder.
  python out/runs/<story>/<run>/scripts/<KEY>.py
      Re-runs one approved case (into <run>/reruns/<time>/).

Safety: QMetry is only read (GET and POST .../search); results are never sent to QMetry. Only the
AURORA_URL host is allowed; the guard never clicks Approve and stops after max_wrong_signins; cases
that would need more wrong sign-ins than that are skipped before the run. Secret values never reach
the console, scripts, results or traces (traces are redacted, then checked, else deleted).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from testcase_gen.agent.trace import redact, redact_obj

TEST_ID_RE = re.compile(r"Test ID:\s*([A-Z][A-Z0-9]*-\d+-TC\d+)")
CORRECT_USER = re.compile(r"^\s*\$TEST_USER(?::(?:upper|lower))?\s*$")
CORRECT_PASSWORD = "$TEST_PASSWORD"


def _p(*a):
    print(*(redact(str(x), keep_examples=True) for x in a), flush=True)


# ---- reading QMetry ---------------------------------------------------------------------------
def _name(x) -> str:
    return str(x.get("name", "")) if isinstance(x, dict) else str(x or "")


def _version_no(row: dict) -> int:
    v = row.get("version")
    if isinstance(v, dict):
        return int(v.get("versionNo") or v.get("no") or 1)
    return int(v or 1)


def page_label_for(folder: list[str], cfg, cases: list[dict]) -> str | None:
    """The knowledge page label of a QMetry folder (qmetry.folders is label -> folder name)."""
    folders = cfg.qmetry.get("folders").to_dict() if cfg.qmetry.get("folders") else {}
    for label, name in folders.items():
        if str(name).casefold() == folder[-1].casefold():
            return label
    firsts = [c["labels"][0] for c in cases if c.get("labels")]
    return firsts[0] if firsts else None


def page_model_for(label: str | None, cfg) -> dict:
    """The page's knowledge doc is the translator's page model (no generated local files are read)."""
    from testcase_gen.agent.knowledge import Knowledge
    if not label:
        return {}
    kn = Knowledge(cfg.knowledge_dir)
    try:
        pd = kn.page_doc(label)
    except Exception:  # noqa: BLE001  no page doc: the translator works from the case text only
        return {"page": label}
    return {"page": label, "page_doc": pd.text}


def belongs_to(test_id: str | None, key: str, story: str, key_map: dict) -> bool:
    if not test_id:
        return key.startswith(story + "-")
    old = test_id.rsplit("-TC", 1)[0]
    return old == story or key_map.get(old) == story


def fetch_cases(cfg, story: str, folder: list[str], *, client=None, log=_p) -> tuple[list[dict], dict]:
    """Read the story's cases in `folder` from QMetry (read-only). Returns (cases, info)."""
    from testcase_gen.agent.jira_source import story_key_map
    from testcase_gen.agent.qmetry import QMetryError, _find_folder, client_from_config

    client = client or client_from_config(cfg)          # read-only client: writes raise
    if getattr(client, "allow_writes", False):
        raise QMetryError("a test run reads QMetry only; refusing a client that can write")
    pid = cfg.qmetry.project_id
    fid, found = _find_folder(client.folders(pid), folder)
    if fid is None or found < len(folder):
        raise QMetryError(f"QMetry folder {'/'.join(folder)} not found in project {cfg.qmetry.project_key}")
    rows = client.folder_cases(pid, fid)
    key_map = story_key_map(cfg)
    cases, other = [], []
    for r in rows:
        if r.get("archived"):
            continue
        m = TEST_ID_RE.search(r.get("description") or "")
        tid = m.group(1) if m else None
        if not belongs_to(tid, r.get("key", ""), story, key_map):
            other.append(r.get("key"))
            continue
        no = _version_no(r)
        steps = client.test_steps(r["id"], no)
        cases.append({
            "id": r["key"], "test_id": tid, "qmetry_id": r["id"], "qmetry_version": no, "story": story,
            "summary": r.get("summary") or "", "description": r.get("description") or "",
            "precondition": r.get("precondition") or "",
            "labels": [_name(x) for x in r.get("labels") or [] if _name(x)],
            "priority": _name(r.get("priority")), "status": _name(r.get("status")),
            "steps": [{"step_no": i, "step_description": s.get("stepDetails") or "",
                       "input_data": s.get("testData") or "", "expected_outcome": s.get("expectedResult") or ""}
                      for i, s in enumerate(steps, 1)],
        })
    label = page_label_for(folder, cfg, cases)
    pm = page_model_for(label, cfg)
    for c in cases:
        c["page_model"] = pm
    cases.sort(key=lambda c: int(re.sub(r"\D", "", c["id"].rsplit("-", 1)[-1]) or 0))
    log(f"QMetry {'/'.join(folder)}: {len(rows)} case(s), {len(cases)} for {story}"
        + (f", {len(other)} for other stories (ignored)" if other else ""))
    return cases, {"folder": "/".join(folder), "folder_cases": len(rows), "other_story": other,
                   "page_label": label, "qmetry_calls": list(getattr(client, "calls", []))}


# ---- scripts ----------------------------------------------------------------------------------
def count_wrong_signins(script: dict) -> int:
    """Most wrong sign-ins sent in a row by a script (an empty form is refused on the page, not sent)."""
    from testcase_gen.runner.run_cases import LOGIN_DEFAULTS, _norm
    creds: dict = {}
    in_a_row = most = 0
    email_l, pw_l, submit = (_norm(LOGIN_DEFAULTS[k]) for k in ("email_label", "password_label", "submit"))
    for a in script.get("actions", []) or []:
        if a.get("manual"):
            break
        verb = a.get("do")
        lab = _norm(a.get("label") or a.get("name") or a.get("target"))
        if verb == "fill" and lab in (email_l, pw_l):
            creds["email" if lab == email_l else "password"] = str(a.get("value") or "")
            continue
        is_submit = (verb == "click" and any(_norm(a.get(k)) == submit for k in ("name", "text", "target", "label"))) \
            or (verb == "press" and str(a.get("key", "")).lower() == "enter" and (lab in (email_l, pw_l) or creds))
        if not is_submit:
            continue
        e, pw = creds.get("email", ""), creds.get("password", "")
        creds = {}
        if not e.strip() and not pw:
            continue
        if CORRECT_USER.match(e) and pw == CORRECT_PASSWORD:
            in_a_row = 0
        else:
            in_a_row += 1
            most = max(most, in_a_row)
    return most


def describe_action(a: dict) -> str:
    """One action in plain words (for PLAN.md and the .py header)."""
    if a.get("manual"):
        return f"MANUAL, not run: {a.get('why') or 'manual step'}"
    verb = a.get("do")
    who = (f"{a['role']} \"{a.get('name') or a.get('text') or a.get('target') or ''}\"" if a.get("role")
           else f"\"{a.get('label') or a.get('text') or a.get('name') or a.get('target') or ''}\"")
    if a.get("row"):
        who += f" in row {a['row']}"
    absent = str(a.get("value") or "").lower() in ("absent", "hidden", "not shown")
    return {
        "goto": lambda: f"open {a.get('target') or '/'}",
        "click": lambda: f"click {who}", "check": lambda: f"tick {who}", "uncheck": lambda: f"untick {who}",
        "fill": lambda: f"type {a.get('value')!r} into {who}" if a.get("value") != "" else f"clear {who}",
        "select": lambda: f"choose {a.get('value')!r} in {who}",
        "press": lambda: f"press {a.get('key')}" + (f" in {who}" if any(a.get(k) for k in ("label", "role", "text", "target", "name")) else ""),
        "wait_for_text": lambda: f"wait until \"{a.get('text')}\" shows",
        "expect_text": lambda: f"check \"{a.get('text')}\" is {'NOT ' if absent else ''}shown"
                               + (f" in {a['where']}" if a.get("where") not in (None, "page") else ""),
        "expect_visible": lambda: f"check {who} is {'hidden' if absent else 'visible'}",
        "expect_disabled": lambda: f"check {who} is {'enabled' if str(a.get('value')).lower() == 'enabled' else 'greyed out'}",
        "note_value": lambda: f"note {who} as {a.get('name')}",
        "restore_value": lambda: f"put back the value noted as {a.get('name')}",
        "set_viewport": lambda: f"set window size {a.get('value')}",
        "throttle": lambda: f"network speed {a.get('value')}",
        "reload": lambda: "reload the page",
    }.get(verb, lambda: f"{verb} {who}")()


RERUN_PY = '''"""{key}: {summary}
Test ID {test_id}. QMetry {key} version {version}. Story {story}.

What this script does (the runner executes {key}.json next to this file, under the same safety guard):
{plan}

Re-run this one case in a visible browser (only after the run was approved):
    uv run python {rel}
Add --headless to hide the browser. Results go to ../reruns/<time>/.
"""
import sys
from pathlib import Path

_here = Path(__file__).resolve()
for _p in _here.parents:
    if (_p / "pyproject.toml").exists():
        sys.path.insert(0, str(_p))
        break

from testcase_gen.runner.qmetry_run import rerun_script  # noqa: E402

if __name__ == "__main__":
    sys.exit(rerun_script(_here.with_suffix(".json"), headless="--headless" in sys.argv[1:]))
'''


def plan_lines(case: dict, script: dict | None) -> list[str]:
    by_step: dict[int, list[dict]] = {}
    for a in (script or {}).get("actions", []):
        by_step.setdefault(int(a.get("step") or 0), []).append(a)
    out = []
    for s in case["steps"]:
        out.append(f"  Step {s['step_no']}: {s['step_description']}")
        if s.get("input_data"):
            out.append(f"      data: {s['input_data']}")
        if s.get("expected_outcome"):
            out.append(f"      expected: {s['expected_outcome']}")
        for a in by_step.get(s["step_no"], []):
            out.append(f"      -> {describe_action(a)}")
    return [redact(x, keep_examples=True) for x in out]


def _rel(p: Path) -> str:
    from testcase_gen.agent.config import REPO_ROOT
    try:
        return p.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return p.resolve().as_posix()


def _code(entries: list[dict]) -> str:
    blob = json.dumps([[e["key"], e["source_hash"], e["script_hash"], e["decision"]] for e in entries],
                      sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:10]


def _decision(case: dict, script: dict | None, run_ids: set, skip_by_id: dict) -> str:
    if script is None:
        return "Skipped: script invalid"
    if case["id"] in run_ids:
        m = min((int(a.get("step") or 0) for a in script.get("actions", []) if a.get("manual")), default=None)
        return "Run" if m is None else f"Run until manual step {m} (then Not finished)"
    s = skip_by_id.get(case["id"]) or {}
    return f"{s.get('result', 'Skipped')}: {s.get('skip_reason', '')}"


def _order(run: list[dict]) -> dict[str, int]:
    return {c["id"]: i for i, c in enumerate(run, 1)}


def dry_run(cfg, story: str, folder: list[str], *, qclient=None, llm=None, now=None, log=_p) -> tuple[Path, str]:
    """Build every script and the plan. Returns (run_dir, approval code). Never opens the dev site."""
    from testcase_gen.agent.llm import get_client
    from testcase_gen.agent.trace import Trace, new_run_id
    from testcase_gen.runner.load_filter import filter_cases
    from testcase_gen.runner.translate import ScriptInvalid, script_hash, source_hash, translate

    cases, info = fetch_cases(cfg, story, folder, client=qclient, log=log)
    if not cases:
        raise RuntimeError(f"no {story} cases found in QMetry folder {'/'.join(folder)}")
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    run_dir = cfg.out_dir / "runs" / story / stamp
    sdir = run_dir / "scripts"
    sdir.mkdir(parents=True, exist_ok=True)
    (run_dir / "cases.json").write_text(json.dumps(redact_obj(cases, keep_examples=True), indent=1, ensure_ascii=False),
                                        encoding="utf-8")
    cache_root = cfg.out_dir / "runs"                  # cache: out/runs/<story>/scripts/<KEY>.json
    llm = llm or get_client(cfg)
    llm.start_story(story, trace=Trace(new_run_id(), run_dir / "translate-trace.jsonl"))
    scripts: dict[str, dict | None] = {}
    for i, c in enumerate(cases, 1):
        log(f"[{i}/{len(cases)}] {c['id']}  translating: {c['summary']}")
        try:
            s = translate(c, c["page_model"], llm, cache_root)
        except ScriptInvalid as e:
            log(f"      script invalid: {'; '.join(e.errors)[:300]}")
            s = None
        scripts[c["id"]] = s
        if s is not None:
            c["wrong_signins"] = count_wrong_signins(s)
            shutil.copyfile(cache_root / story / "scripts" / f"{c['id']}.json", sdir / f"{c['id']}.json")
    ok_cases = [c for c in cases if scripts[c["id"]] is not None]
    run, skip = filter_cases(ok_cases, cfg)
    run_ids, order = {c["id"] for c in run}, _order(run)
    skip_by_id = {s["test_id"]: s for s in skip}
    entries = []
    for c in cases:
        s = scripts[c["id"]]
        entries.append({"key": c["id"], "test_id": c["test_id"], "qmetry_id": c["qmetry_id"],
                        "qmetry_version": c["qmetry_version"], "summary": c["summary"],
                        "source_hash": source_hash(c, c["page_model"]),
                        "script_hash": script_hash(s) if s else None,
                        "wrong_signins": c.get("wrong_signins"),
                        "decision": _decision(c, s, run_ids, skip_by_id), "order": order.get(c["id"])})
        if s is not None:
            body = RERUN_PY.format(key=c["id"], summary=c["summary"].replace('"', "'"), test_id=c["test_id"],
                                   version=c["qmetry_version"], story=story,
                                   plan="\n".join(plan_lines(c, s)).replace('"""', "'''"),
                                   rel=_rel(sdir / f"{c['id']}.py"))
            (sdir / f"{c['id']}.py").write_text(redact(body, keep_examples=True), encoding="utf-8")
    code = _code(entries)
    plan = {"story": story, "folder": "/".join(folder), "created": stamp, "code": code, "approved": None,
            "page_label": info["page_label"], "cases": entries}
    (run_dir / "plan.json").write_text(json.dumps(redact_obj(plan, keep_examples=True), indent=1, ensure_ascii=False), encoding="utf-8")
    (run_dir / "PLAN.md").write_text(_plan_md(plan, cases, scripts), encoding="utf-8")
    n_run = len(run)
    log("")
    log(f"DRY RUN done: {len(cases)} case(s), {n_run} to run, {len(cases) - n_run} not run. "
        f"Nothing was opened on the dev site.")
    log(f"  plan:    {run_dir / 'PLAN.md'}")
    log(f"  scripts: {sdir}")
    log(f"  approval code: {code}")
    return run_dir, code


def _plan_md(plan: dict, cases: list[dict], scripts: dict) -> str:
    L = [f"# Test run plan: {plan['story']} (QMetry folder {plan['folder']})", "",
         f"Dry run {plan['created']}. Nothing has run on the dev site yet. Approval code: `{plan['code']}`.",
         "", "Safety: only the AURORA_URL host is opened; Approve is never clicked; changed values are put back;",
         "nothing is sent to QMetry. `$TEST_USER` and `$TEST_PASSWORD` are filled from .env at run time.", "",
         "| # | QMetry key | Test ID | Summary | Decision |", "|---|---|---|---|---|"]
    for e in sorted(plan["cases"], key=lambda e: (e["order"] is None, e["order"] or 0)):
        L.append(f"| {e['order'] or '-'} | {e['key']} | {e['test_id'] or ''} | {e['summary']} | {e['decision']} |")
    L.append("")
    by_key = {e["key"]: e for e in plan["cases"]}
    for c in cases:
        e = by_key[c["id"]]
        L += [f"## {c['id']}: {c['summary']}", "",
              f"Test ID {c['test_id']}. Labels: {', '.join(c['labels']) or 'none'}. Decision: **{e['decision']}**."
              + (f" Wrong sign-ins in a row: {e['wrong_signins']}." if e.get("wrong_signins") else ""), ""]
        if c.get("precondition"):
            L += [f"Precondition: {c['precondition']}", ""]
        L += ["```", *plan_lines(c, scripts.get(c["id"])), "```", ""]
    return redact("\n".join(L) + "\n", keep_examples=True)


# ---- live run ---------------------------------------------------------------------------------
class Refused(RuntimeError):
    pass


def _run_cfg(cfg, *, headless: bool, slow_mo: int):
    """Only the AURORA_URL host, visible browser, slow motion, a trace per case."""
    from testcase_gen.agent.config import MissingSecret, secret
    try:
        url = secret("AURORA_URL", cfg)
    except MissingSecret:
        raise Refused("AURORA_URL is not set in .env. Add it (the dev site address), then run again.") from None
    for name in ("TEST_USER", "TEST_PASSWORD"):
        try:
            secret(name, cfg)
        except MissingSecret:
            raise Refused(f"{name} is not set in .env (see the `secrets` map in agent.yaml).") from None
    host = urlparse(url).hostname
    if not host:
        raise Refused("AURORA_URL in .env is not a full http(s) address.")
    return cfg.with_overrides({"run": {"allowed_hosts": [host], "headless": headless, "slow_mo_ms": slow_mo,
                                       "trace_cases": True, "manual_stop_result": "Not finished"}})


def _progress_printer(log=_p, problems: dict | None = None):
    state = {"step": None}
    problems = problems or {}

    def progress(event, **kw):
        if event == "case_start":
            state["step"] = None
            log(f"\n[{kw['index']}/{kw['total']}] {kw['case_id']}  {kw['summary']}")
        elif event == "step":
            log(f"      step {kw['step']}: {kw['text'][:110]}")
        elif event == "recheck":
            log("      failed once: running it again on a fresh page")
        elif event == "case_end":
            at = f" (step {kw['failed_at_step']})" if kw.get("failed_at_step") else ""
            flag = "   [script problem: result not reliable]" if kw.get("case_id") in problems else ""
            log(f"   => {kw['result']}{at}{flag}")
    return progress


def _load_plan(run_dir: Path) -> dict:
    p = run_dir / "plan.json"
    if not p.exists():
        raise Refused(f"{p} not found: run the dry run first (--dry-run).")
    return json.loads(p.read_text(encoding="utf-8"))


def _load_scripts(run_dir: Path, plan: dict) -> dict:
    from testcase_gen.runner.translate import script_hash
    out = {}
    for e in plan["cases"]:
        if e["script_hash"] is None:
            out[e["key"]] = None
            continue
        p = run_dir / "scripts" / f"{e['key']}.json"
        s = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
        if s is None or script_hash(s) != e["script_hash"]:
            raise Refused(f"script {p.name} changed or is missing since the dry run; run a new dry run.")
        out[e["key"]] = s
    return out


def live_run(cfg, story: str, run_dir: Path, approve: str, *, headless: bool = False, slow_mo: int = 500,
             qclient=None, browser=None, log=_p) -> int:
    """Run the approved plan on the dev site. Exit 0 finished, 2 refused/stopped."""
    from testcase_gen.runner import run_cases
    from testcase_gen.runner.load_filter import filter_cases
    from testcase_gen.runner.report import write_results
    from testcase_gen.runner.translate import source_hash

    run_dir = Path(run_dir)
    try:
        plan = _load_plan(run_dir)
        if plan["story"] != story:
            raise Refused(f"{run_dir} is a plan for {plan['story']}, not {story}.")
        if approve != plan["code"]:
            raise Refused(f"approval code {approve!r} does not match this plan ({plan['code']}). "
                          "Check PLAN.md, then pass its code.")
        scripts = _load_scripts(run_dir, plan)
        cases, _ = fetch_cases(cfg, story, plan["folder"].split("/"), client=qclient, log=log)
        by_key = {e["key"]: e for e in plan["cases"]}
        now_keys = {c["id"] for c in cases}
        changed = [c["id"] for c in cases if c["id"] not in by_key
                   or source_hash(c, c["page_model"]) != by_key[c["id"]]["source_hash"]]
        gone = sorted(set(by_key) - now_keys)
        if changed or gone:
            raise Refused("QMetry changed since the dry run (" + ", ".join(
                [f"changed/new: {', '.join(changed)}"] * bool(changed) + [f"gone: {', '.join(gone)}"] * bool(gone))
                + "). Run a new dry run.")
        rcfg = _run_cfg(cfg, headless=headless, slow_mo=slow_mo)
    except Refused as e:
        log(f"REFUSED: {e}")
        return 2
    for c in cases:
        c["wrong_signins"] = by_key[c["id"]].get("wrong_signins") or 0
    ok = [c for c in cases if scripts.get(c["id"]) is not None]
    run, skip = filter_cases(ok, rcfg)
    skip += [_invalid_entry(c) for c in cases if scripts.get(c["id"]) is None]
    plan["approved"] = {"code": approve, "at": datetime.now().isoformat(timespec="seconds")}
    (run_dir / "plan.json").write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    log(f"\nRunning {len(run)} case(s) on the dev site ({'hidden' if headless else 'visible'} browser, "
        f"slow motion {slow_mo} ms). {len(skip)} not run. Results stay in {run_dir}.")
    for s in skip:
        log(f"  not run: {s['test_id']}  {s['result']} ({s.get('skip_reason') or ''})")
    problems = script_problems(run_dir)
    if problems:
        log(f"  known script problems (flagged in the report): {', '.join(problems)}")
    results, code = run_cases.run_all(run, scripts, rcfg, run_dir, browser=browser,
                                      progress=_progress_printer(log, problems))
    meta = dict(run_cases.LAST_RUN)
    xlsx, md = write_results(results, skip, meta.get("guard_log"), meta.get("data_diffs"), run_dir, meta=meta)
    report = write_report(run_dir, plan, results, skip, meta, cases, int(rcfg.run.max_wrong_signins))
    leaks = scan_for_secrets(run_dir, _public_text(cases))
    log("")
    if meta.get("aborted"):
        log(f"RUN STOPPED: {meta['aborted']}")
    log(_totals_line(results + skip))
    log(f"  report:  {report}\n  table:   {xlsx}\n  summary: {md}")
    if leaks:
        log(f"WARNING: {len(leaks)} file(s) held a secret value and were deleted: "
            f"{', '.join(p.name for p in leaks)}")
    log("Nothing was sent to QMetry.")
    return code


def _public_text(cases: list[dict]) -> str:
    """Text of the cases as read from QMetry plus the page doc: words shown on the page, never secrets."""
    parts = []
    for c in cases:
        parts += [c.get("summary", ""), c.get("description", ""), c.get("precondition", ""),
                  (c.get("page_model") or {}).get("page_doc", "")]
        parts += [s.get(k, "") for s in c.get("steps", []) for k in ("step_description", "expected_outcome")]
    return " ".join(str(p) for p in parts)


def _invalid_entry(c: dict) -> dict:
    from testcase_gen.runner.load_filter import skip_entry
    return redact_obj(skip_entry(c, "Skipped", "script invalid", "Skipped: no valid script was built."))


def _totals_line(rows: list[dict]) -> str:
    from collections import Counter
    n = Counter(r["result"] for r in rows)
    return "Totals: " + ", ".join(f"{k} {v}" for k, v in sorted(n.items(), key=lambda kv: -kv[1]))


def script_problems(run_dir: Path) -> dict[str, str]:
    """Optional <run_dir>/script-problems.json: {case key: why the script does not match its case}.
    A person's review note; it changes no script, so the approval code stays valid."""
    p = Path(run_dir) / "script-problems.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def write_report(run_dir: Path, plan: dict, results: list[dict], skip: list[dict], meta: dict,
                 cases: list[dict], limit: int = 4) -> Path:
    from collections import Counter
    rows = {r["test_id"]: r for r in results + skip}
    tid = {c["id"]: c.get("test_id") or "" for c in cases}
    n = Counter(r["result"] for r in rows.values())
    gc = meta.get("guard_counts") or {}
    problems = script_problems(run_dir)
    L = [f"# Test run report: {plan['story']} (QMetry folder {plan['folder']})", "",
         f"Run {datetime.now().strftime('%d %b %Y %H:%M')} on the dev site, from the dry-run plan "
         f"{plan['created']} (approval code `{plan['code']}`). Cases were read from QMetry; nothing was sent back.",
         "", "**Totals:** " + ", ".join(f"{k} {v}" for k, v in sorted(n.items(), key=lambda kv: -kv[1])), "",
         "| QMetry key | Test ID | Summary | Result | Failed at step | Evidence | Notes |",
         "|---|---|---|---|---|---|---|"]
    for key in sorted(rows, key=lambda k: int(re.sub(r"\D", "", k.rsplit("-", 1)[-1]) or 0)):
        r = rows[key]
        ev = []
        if r.get("screenshot"):
            ev.append(f"[screenshot]({r['screenshot']})")
        tr = run_dir / "traces" / f"{key}.zip"
        if tr.exists():
            ev.append(f"[trace](traces/{key}.zip)")
        note = " ".join(str(r.get("notes") or "").split())[:200].replace("|", "/")
        result = r["result"] + (" ⚠ script problem" if key in problems else "")
        L.append(f"| {key} | {tid.get(key, '')} | {r.get('summary', '')} | {result} | "
                 f"{r.get('failed_at_step') or ''} | {' '.join(ev)} | {note} |")
    if problems:
        L += ["", "## Script problems (known before the run)", "",
              "These scripts were reviewed after the dry run and do not match their case. Their results say "
              "nothing reliable about the app; re-check them by hand or fix the script and run again.", ""]
        for key, why in problems.items():
            got = rows.get(key, {}).get("result", "not run")
            L.append(f"- **{key}** (result: {got}): {why}")
    fails = [r for r in rows.values() if r["result"].startswith("Fail")]
    if fails:
        L += ["", "## Failures", ""]
        for r in fails:
            L += [f"- **{r['test_id']}** step {r.get('failed_at_step')}: expected {r.get('expected') or '-'}; "
                  f"actual {r.get('actual') or '-'}"]
    L += ["", "## Safety", "",
          f"- Approve clicks blocked: {gc.get('approve_clicks_blocked', 0)}; requests blocked: "
          f"{gc.get('requests_blocked', 0)}; other hosts refused: {gc.get('hosts_refused', 0)}.",
          f"- Most wrong sign-ins in a row: {gc.get('max_wrong_signins_in_a_row', 0)} (limit {limit}).",
          f"- Data compare after the run: {'clean' if not meta.get('data_diffs') else meta['data_diffs']}.",
          f"- Run stopped early: {meta.get('aborted') or 'no'}.",
          "- Traces hold DOM snapshots without screen frames; secret values are replaced with [REDACTED]."
          + (f" Traces dropped (could not be cleaned): {', '.join(meta['traces_dropped'])}."
             if meta.get("traces_dropped") else ""),
          "- Open a trace with: `uv run playwright show-trace traces/<KEY>.zip`.",
          "- Results were not sent to QMetry (qmetry.results.enabled is false)."]
    p = run_dir / "REPORT.md"
    p.write_text(redact("\n".join(L) + "\n"), encoding="utf-8")
    return p


def scan_for_secrets(run_dir: Path, public_text: str = "") -> list[Path]:
    """Delete any saved text file under run_dir that holds a secret value. Returns the deleted paths.
    A value that is also ordinary text of the cases (a login that is a plain word shown on the page) is
    still masked in what is written, but finding that word is not a leak, so it does not delete files."""
    from testcase_gen.runner.run_cases import _secret_variants
    pub = public_text.lower()
    variants = [v.encode("utf-8") for v in _secret_variants() if v.lower() not in pub]
    bad = []
    for p in Path(run_dir).rglob("*"):
        if p.is_file() and p.suffix.lower() in (".json", ".md", ".py", ".jsonl", ".txt", ".zip", ".xlsx"):
            if p.suffix.lower() in (".zip", ".xlsx"):
                import zipfile
                try:
                    with zipfile.ZipFile(p) as z:
                        data = b"".join(z.read(i) for i in z.infolist())
                except zipfile.BadZipFile:
                    data = p.read_bytes()
            else:
                data = p.read_bytes()
            if any(v in data for v in variants):
                p.unlink()
                bad.append(p)
    return bad


# ---- re-run one case --------------------------------------------------------------------------
def rerun_script(script_json: Path, *, headless: bool = False, slow_mo: int = 500, browser=None,
                 cfg=None, log=_p) -> int:
    """Re-run one approved case from a run folder (no QMetry or LLM call). Exit 0 finished, 2 refused."""
    from testcase_gen.agent.config import load_config
    from testcase_gen.runner import run_cases
    from testcase_gen.runner.load_filter import filter_cases
    from testcase_gen.runner.report import write_results
    from testcase_gen.runner.translate import script_hash

    script_json = Path(script_json)
    run_dir = script_json.parent.parent
    cfg = cfg or load_config()
    try:
        plan = _load_plan(run_dir)
        if not plan.get("approved"):
            raise Refused("this plan was never approved for a live run; run it once with --approve <code>.")
        key = script_json.stem
        entry = next((e for e in plan["cases"] if e["key"] == key), None)
        script = json.loads(script_json.read_text(encoding="utf-8"))
        if entry is None or script_hash(script) != entry["script_hash"]:
            raise Refused(f"{script_json.name} is not the approved script for {key}.")
        case = next(c for c in json.loads((run_dir / "cases.json").read_text(encoding="utf-8")) if c["id"] == key)
        case["wrong_signins"] = entry.get("wrong_signins") or 0
        rcfg = _run_cfg(cfg, headless=headless, slow_mo=slow_mo)
    except Refused as e:
        log(f"REFUSED: {e}")
        return 2
    run, skip = filter_cases([case], rcfg)
    out = run_dir / "reruns" / datetime.now().strftime("%Y%m%d-%H%M%S")
    results, code = run_cases.run_all(run, {key: script}, rcfg, out, browser=browser,
                                      progress=_progress_printer(log))
    meta = dict(run_cases.LAST_RUN)
    write_results(results, skip, meta.get("guard_log"), meta.get("data_diffs"), out, meta=meta)
    scan_for_secrets(out, _public_text([case]))
    for s in skip:
        log(f"{key}: {s['result']} ({s.get('skip_reason')})")
    log(f"Results: {out}")
    return code


# ---- CLI --------------------------------------------------------------------------------------
def run_cli(args, cfg) -> int:
    from testcase_gen.agent.qmetry import QMetryError
    rq = cfg.qmetry.get("results")
    if rq and rq.get("enabled"):
        _p("Note: qmetry.results.enabled is true, but this command never sends results to QMetry.")
    folder = [p for p in (args.folder or "").split("/") if p]
    try:
        if args.dry_run:
            if not folder:
                _p("--folder is required for the dry run (e.g. Aurora/Login)")
                return 1
            dry_run(cfg, args.story, folder)
            _p(f"Review PLAN.md. To run it: testcase-gen run-qmetry --story {args.story} "
               f"--run-dir <the run folder above> --approve <code>")
            return 0
        if not (args.run_dir and args.approve):
            _p("A live run needs --run-dir <dry-run folder> and --approve <code> from that dry run.")
            return 1
        return live_run(cfg, args.story, Path(args.run_dir), args.approve, headless=args.headless,
                        slow_mo=args.slow_mo)
    except (QMetryError, RuntimeError) as e:
        _p(f"STOPPED: {redact(str(e))}")
        return 2
