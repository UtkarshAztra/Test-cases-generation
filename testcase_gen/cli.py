"""Subcommand handlers. Each returns an exit code (0 OK, 1 issues, 2 stopped)."""
from __future__ import annotations

import json
import sys
from pathlib import Path



def _store(cfg):
    from testcase_gen.storage import get_store
    return get_store(cfg)

def _p(*a):
    print(*a, flush=True)


# ------------------------------------------------------------------ Part A
def _generate_keys(keys: list[str], args, cfg, *, client=None) -> tuple[int, list]:
    from testcase_gen.agent.jira_source import JiraError, StoryNotFound
    from testcase_gen.agent.llm import BudgetExceeded, StepFailed
    from testcase_gen.agent.pipeline import export_results, generate
    from testcase_gen.agent.read_story import InputStop

    code, results = 0, []
    for key in keys:
        _p(f"== {key}")
        try:
            r = generate(key, cfg, dry_run=args.dry_run, client=client,
                         assumptions_only=getattr(args, "assumptions_only", False))
        except InputStop as e:
            _p(f"STOPPED {key}: {e.reason}\nQUESTION: {e.question}")
            code = max(code, 2)
            continue
        except JiraError as e:
            # auth/network problem: every later story would fail the same way
            _p(f"STOPPED at {key}: {e}")
            code = max(code, 2)
            break
        except StoryNotFound as e:
            _p(f"FAILED {key}: {e.args[0] if e.args else e}")
            code = max(code, 1)
            continue
        except (StepFailed, BudgetExceeded) as e:
            _p(f"FAILED {key}: {e}")
            code = max(code, 1)
            continue
        except ValueError as e:
            if "auth" not in str(e).lower():
                raise
            # expired/invalid Databricks login: every later story would fail the same way
            _p(f"STOPPED at {key}: Databricks login failed. Run `databricks auth login --profile "
               f"{cfg.llm.get('databricks_profile') or 'DEFAULT'}` and re-run.")
            code = max(code, 1)
            break
        results.append(r)
        n_steps = sum(len(c["steps"]) for c in r.cases)
        _p(f"{key}: {len(r.cases)} cases, {n_steps} steps, ACs covered "
           f"{len({a for c in r.cases for a in c['covers']} & set(r.acs))}/{len(r.acs)}, "
           f"review rounds {len(r.review_rounds)}, rule issues {len(r.issues)}, open flags {len(r.open_flags)}")
        code = max(code, r.exit_code)
    if results and not args.dry_run:
        paths = export_results(results, cfg)
        for p in paths:
            _p(f"  wrote {p}")
        _after_generate(results, cfg)
        _qmetry_after_generate(results, cfg)
        from testcase_gen.agent import tracking
        if tracking.enabled(cfg):
            for r in results:
                arts = [p for p in paths if p.name.startswith(r.key) and p.suffix in (".md", ".json")]
                _p(f"  mlflow run {tracking.log_story_result(cfg, r, arts)}")
    elif args.dry_run:
        _p("DRY RUN, nothing written.")
    return code, results


def _after_generate(results, cfg) -> None:
    """Part C hook: persist questions raised by generation."""
    try:
        from testcase_gen.agent.human_loop import collect_questions
    except ImportError:
        return
    qs = collect_questions(results, path=cfg.knowledge_dir / "decisions" / "questions.json", store=_store(cfg))
    _p(f"  open questions: {sum(1 for q in qs if q['status'] == 'open')}")


def _qmetry_after_generate(results, cfg) -> None:
    """output.target: qmetry -> show the push preview (read-only). Never pushes."""
    from testcase_gen.agent import qmetry
    if qmetry.target(cfg) != "qmetry":
        return
    keys = [r.key for r in results]
    try:
        plan = qmetry.preview(cfg, stories=keys)
    except qmetry.QMetryError as e:
        _p(f"  QMetry preview not available: {e}")
        return
    _p(plan.render())
    _p(f"  To push: testcase-gen qmetry push {' '.join('--story ' + k for k in keys)} --approve {plan.code}")


def cmd_qmetry(args, cfg) -> int:
    from testcase_gen.agent import qmetry
    try:
        if args.action == "results":
            return _qmetry_results(args, cfg)
        plan = qmetry.preview(cfg, stories=args.story)
        _p(plan.render())
        if args.action == "preview" or not args.approve:
            if args.action == "push":
                _p("Nothing pushed: re-run with --approve <code> after checking the preview.")
            elif qmetry.target(cfg) != "qmetry":
                _p("output.target is disk: set output.target: qmetry in agent.yaml before pushing.")
            return 1 if plan.problems else 0
        done = qmetry.push(cfg, approve=args.approve, stories=args.story, log=_p)
    except qmetry.NotApproved as e:
        _p(f"NOT PUSHED: {e}")
        return 2
    except qmetry.QMetryError as e:
        _p(f"STOPPED: {e}")
        return 2
    _p(f"Pushed: {done['created']} created, {done['updated']} updated, {done['skipped']} unchanged. "
       f"Mapping: {done['map_file']}")
    return 0


def _qmetry_results(args, cfg) -> int:
    from testcase_gen.agent import qmetry
    if not args.run_dir:
        _p("results needs --run-dir out/runs/<time>")
        return 2
    rows = json.loads((Path(args.run_dir) / "results.json").read_text(encoding="utf-8"))
    rq = cfg.qmetry.get("results")
    summary = (rq.get("cycle_summary") if rq else None) or "UI test run {run}"
    summary = summary.format(product="Aurora", run=Path(args.run_dir).name)
    rp = qmetry.plan_results(cfg, rows, qmetry.client_from_config(cfg))
    counts: dict[str, int] = {}
    for i in rp["items"]:
        counts[i["result"]] = counts.get(i["result"], 0) + 1
    _p(f"QMetry results preview: new Test Cycle '{summary}', {len(rp['items'])} case(s): "
       + (", ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "-"))
    for p in rp["problems"]:
        _p(f"  - {p['kind']}: {p['detail']} ({', '.join(p['cases'][:4])}) - fix: {p['fix']}")
    _p(f"  Approval code: {rp['code']}")
    if not (rq and rq.get("enabled", False)):
        _p("Pushing results is off (qmetry.results.enabled: false).")
    if not args.approve:
        return 1 if rp["problems"] else 0
    qmetry.push_results(cfg, rows, approve=args.approve, summary=summary, log=_p)
    return 0


def cmd_generate(args, cfg) -> int:
    from testcase_gen.agent.pipeline import story_keys
    if args.affected:
        from testcase_gen.agent.human_loop import stories_to_regenerate
        keys = stories_to_regenerate(cfg)
        if not keys:
            _p("No pending decisions: nothing to regenerate.")
            return 0
    else:
        from testcase_gen.agent.jira_source import JiraError
        try:
            keys = story_keys(cfg, getattr(args, "jql", None)) if args.all else [args.story]
        except JiraError as e:
            _p(f"STOPPED: {e}")
            return 2
        if not keys:
            _p("No stories matched.")
            return 0
    code, _ = _generate_keys(keys, args, cfg)
    return code


def cmd_check(args, cfg) -> int:
    from testcase_gen.agent import rules
    from testcase_gen.agent.check_rules import check
    files = sorted(Path(args.dir).rglob("*-testcases.json"))
    if not files:
        _p(f"no *-testcases.json under {args.dir}")
        return 2
    settings = rules.load_settings()
    bad = 0
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8"))
        plan = {"ui_types": d["ui_type_plan"]} if d.get("ui_type_plan") else None
        issues = check(d["test_cases"], d["acceptance_criteria"], plan, settings)
        covered = {a for c in d["test_cases"] for a in c["covers"]} & set(d["acceptance_criteria"])
        _p(f"{d['story']}: {len(d['test_cases'])} cases, ACs covered {len(covered)}/{len(d['acceptance_criteria'])}, "
           f"issues {len(issues)}")
        for i in issues:
            _p(" ", d["story"], *i)
        bad += len(issues)
    _p("OK" if not bad else "ISSUES")
    return 1 if bad else 0


# ------------------------------------------------------------------ Part B
def cmd_test(args, cfg) -> int:
    from testcase_gen.runner.cli_test import run_test
    return run_test(args, cfg)


def cmd_run_qmetry(args, cfg) -> int:
    from testcase_gen.runner.qmetry_run import run_cli
    return run_cli(args, cfg)


def cmd_all(args, cfg) -> int:
    args.dry_run = False
    args.assumptions_only = False
    code, results = _generate_keys([args.story], args, cfg)
    if code >= 2 or not results:
        return code
    args.all = False
    args.include_irreversible = False
    args.allow_lockout = False
    return max(code, cmd_test(args, cfg))


# ------------------------------------------------------------------ Part C
def cmd_questions(args, cfg) -> int:
    from testcase_gen.agent.knowledge import Knowledge
    qs = [q for q in Knowledge(cfg.knowledge_dir, store=_store(cfg)).questions() if q.get("status") == "open"]
    if not qs:
        _p("No open questions.")
    for q in qs:
        _p(f"{q['id']} [{q['story']}] ({q['source']}: {q.get('source_ref', '')}) {q['text']}")
        if q.get("cases_affected"):
            _p(f"    cases: {', '.join(q['cases_affected'])} - meanwhile: {q.get('default_label', '')}")
    return 0


def cmd_decide(args, cfg) -> int:
    from testcase_gen.agent.human_loop import AlreadyAnswered, affected_stories, record_decision
    try:
        d = record_decision(args.id, Path(args.file), kn_root=cfg.knowledge_dir, store=_store(cfg))
    except AlreadyAnswered as e:
        _p(f"REFUSED: {e}")
        return 1
    except KeyError as e:
        _p(f"unknown question: {e}")
        return 1
    _p(f"Recorded {d['id']} for {args.id}. Affected stories: {', '.join(affected_stories([d]))}")
    _p("Run `testcase-gen generate --affected` to regenerate them.")
    return 0


def cmd_compare(args, cfg) -> int:
    if args.step:
        from testcase_gen.eval.step_parity import run_step_parity
        return run_step_parity(args, cfg)
    from testcase_gen.eval.compare_gold import run_compare_cli
    return run_compare_cli(args, cfg)


# ------------------------------------------------------------------ UI
LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")


def cmd_db(args, cfg) -> int:
    """Local Postgres (spec improvements/postgres-storage/05). See testcase_gen/storage/cli.py."""
    from testcase_gen.storage import cli as dbcli
    return dbcli.run(args, cfg)


def cmd_ui(args, cfg) -> int:
    """Start the local web UI. Phase 1 is local only: any other host is refused."""
    ui = cfg.to_dict().get("ui") or {}
    host = args.host or ui.get("host") or "127.0.0.1"
    port = int(args.port or ui.get("port") or 8765)
    if host not in LOCAL_HOSTS:
        _p(f"REFUSED: the UI is local only (host must be one of {', '.join(LOCAL_HOSTS)}), not {host!r}.")
        return 1
    from testcase_gen.storage import StorageError, backend
    if backend(cfg) != "files":
        try:
            _store(cfg).check()
        except StorageError as e:
            _p(f"STOPPED: {e.message}")
            return 2
    import uvicorn
    from testcase_gen.ui.server import create_app
    _p(f"TestCase-Gen UI on http://{'127.0.0.1' if host == 'localhost' else host}:{port}/  (Ctrl+C to stop)")
    uvicorn.run(create_app(cfg), host=host, port=port, log_level="info")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(0)
