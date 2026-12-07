"""`testcase-gen test` (T42): load -> filter -> translate -> approval gate -> run -> report -> questions.

Exit codes: 0 run finished, 1 nothing to run / input problem, 2 stopped (not approved, safety abort,
restore failure).
"""
from __future__ import annotations

from pathlib import Path


def _p(*a):
    print(*a, flush=True)


def _inputs(args, cfg) -> list[Path]:
    if getattr(args, "cases", None):
        return [Path(args.cases)]
    out = cfg.out_dir
    if getattr(args, "all", False):
        return sorted(out.glob("AUR-*/*-testcases.json"))
    return sorted((out / args.story).glob("*-testcases.json"))


def run_test(args, cfg, *, client=None, browser=None) -> int:
    from testcase_gen.agent.llm import get_client
    from testcase_gen.runner import run_cases
    from testcase_gen.runner.load_filter import filter_cases, load_cases
    from testcase_gen.runner.report import write_results
    from testcase_gen.runner.translate import is_approved, translate_all, write_approval

    files = _inputs(args, cfg)
    if not files:
        _p("no test-case JSON found: run `testcase-gen generate` first (or pass --cases)")
        return 1
    cases = load_cases(files, run_fields=getattr(args, "run_fields", None))
    if getattr(args, "story", None):
        cases = [c for c in cases if c["story"] == args.story]
    run, skip = filter_cases(cases, cfg, include_irreversible=args.include_irreversible,
                             allow_lockout=args.allow_lockout)
    _p(f"{len(cases)} cases: {len(run)} to run, {len(skip)} skipped/blocked by filter")

    out_dir = cfg.out_dir
    client = client or get_client(cfg)
    scripts = translate_all(run, client, out_dir)
    invalid = [cid for cid, s in scripts.items() if s is None]
    if invalid:
        _p(f"script invalid ({len(invalid)}): {', '.join(invalid)}")
    stories = sorted({c["story"] for c in run})
    for s in stories:
        _p(f"  approval file: {write_approval(s, out_dir)}")

    if args.dry_run:
        _p("DRY RUN: scripts written, nothing run on the dev environment.")
        return 0
    pending = [s for s in stories if not is_approved(s, out_dir)]
    if pending:
        _p(f"STOPPED: scripts not approved for {', '.join(pending)}. A person must review "
           f"out/<story>/scripts/APPROVAL.md before the first live run.")
        return 2

    from datetime import datetime
    run_dir = out_dir / "runs" / datetime.now().strftime("%Y%m%d-%H%M%S")
    results, code = run_cases.run_all(run, scripts, cfg, run_dir, browser=browser)
    meta = dict(run_cases.LAST_RUN)
    xlsx, md = write_results(results, skip, meta.get("guard_log"), meta.get("data_diffs"), run_dir, meta=meta)
    _p(f"  wrote {xlsx}\n  wrote {md}")
    try:
        from testcase_gen.agent.human_loop import collect_questions
        qs = collect_questions([], run_results=results + skip,
                               path=cfg.knowledge_dir / "decisions" / "questions.json")
        _p(f"  open questions: {sum(1 for q in qs if q['status'] == 'open')}")
    except Exception as e:  # questions are a side output; never mask the run's exit code
        _p(f"  questions not updated: {e}")
    return code
