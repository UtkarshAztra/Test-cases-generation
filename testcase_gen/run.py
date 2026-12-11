"""TestCase-Gen command line.

Exit codes: 0 = OK, 1 = issues left, 2 = stopped (input validation, unapproved
scripts, safety abort, restore failure).
"""
from __future__ import annotations

import argparse
import sys

SUBCOMMANDS = ("generate", "check", "test", "all", "questions", "decide", "compare", "qmetry", "run-qmetry", "db")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="testcase-gen", description="Generate, check and run Aurora UI test cases.")
    ap.add_argument("--config", default=None, help="path to agent.yaml (default: testcase_gen/config/agent.yaml)")
    ap.add_argument("--knowledge", default=None, help="override paths.knowledge (used by tests)")
    ap.add_argument("--out", default=None, help="override paths.out")
    ap.add_argument("--storage", choices=["files", "postgres"], default=None,
                    help="where data is kept (default: storage.backend in agent.yaml)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="Part A: story -> test cases, review, Excel")
    gx = g.add_mutually_exclusive_group(required=True)
    gx.add_argument("--story")
    gx.add_argument("--all", action="store_true")
    gx.add_argument("--affected", action="store_true", help="only stories touched by pending decisions")
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--assumptions-only", action="store_true")
    g.add_argument("--source", choices=["file", "jira"], default=None,
                   help="where stories come from (default: input.source in agent.yaml)")
    g.add_argument("--target", choices=["disk", "qmetry"], default=None,
                   help="override output.target for this run (disk = files only)")
    g.add_argument("--jql", default=None, help="with --all and --source jira: which issues (default: jira.jql)")

    c = sub.add_parser("check", help="rule checks on existing test-case JSON")
    c.add_argument("--dir", required=True)

    t = sub.add_parser("test", help="Part B: run cases on the dev environment")
    tx = t.add_mutually_exclusive_group(required=True)
    tx.add_argument("--story")
    tx.add_argument("--all", action="store_true")
    t.add_argument("--dry-run", action="store_true")
    t.add_argument("--include-irreversible", action="store_true")
    t.add_argument("--allow-lockout", action="store_true")
    t.add_argument("--cases", default=None, help="case JSON file/folder instead of out/<story> (e.g. Phase 0 gold)")
    t.add_argument("--run-fields", default=None, help="JSON of extra run fields per case ID (gold input)")

    a = sub.add_parser("all", help="generate then test one story")
    a.add_argument("--story", required=True)

    sub.add_parser("questions", help="list open questions (Part C)")

    d = sub.add_parser("decide", help="record a decision for a question")
    d.add_argument("--id", required=True)
    d.add_argument("--file", required=True)

    cp = sub.add_parser("compare", help="compare with the Phase 0 gold set")
    cp.add_argument("--gold", required=True)
    cp.add_argument("--repeats", type=int, default=3)
    cp.add_argument("--step", choices=["page_model", "plan"], default=None)
    cp.add_argument("--rescore", default=None, help="score an existing run dir without regenerating")

    qm = sub.add_parser("qmetry", help="QMetry output: preview (read-only), push after approval, run results")
    qm.add_argument("action", choices=["preview", "push", "results"])
    qm.add_argument("--story", action="append", default=None, help="story key (repeatable); default: all in --out")
    qm.add_argument("--approve", default=None, help="approval code shown by the preview")
    qm.add_argument("--run-dir", default=None, help="results: run folder with results.json (out/runs/<time>)")
    rq = sub.add_parser("run-qmetry", help="run a story's QMetry cases on the dev site; results stay local")
    rq.add_argument("--story", required=True, help="Jira story key, e.g. KAN-4")
    rq.add_argument("--folder", default=None, help="QMetry folder for the dry run, e.g. Aurora/Login")
    rq.add_argument("--dry-run", action="store_true", help="build scripts and PLAN.md only; nothing runs")
    rq.add_argument("--run-dir", default=None, help="live run: the dry-run folder out/runs/<story>/<time>")
    rq.add_argument("--approve", default=None, help="live run: approval code printed by the dry run")
    rq.add_argument("--slow-mo", type=int, default=500, help="milliseconds between browser actions (default 500)")
    rq.add_argument("--headless", action="store_true", help="hide the browser (default: visible)")
    db = sub.add_parser("db", help="local Postgres: up, down, status, shell, backup, migrate, check, import, export")
    db.add_argument("action", choices=["up", "down", "status", "shell", "backup", "migrate", "check", "import",
                                       "export"])
    db.add_argument("--replace", action="store_true", help="import: clear this namespace first (files untouched)")
    db.add_argument("--to", default=None, help="export: target folder (default: exports/<timestamp>/)")
    u = sub.add_parser("ui", help="local web UI: stories, generate, edit, preview and approve QMetry commits")
    u.add_argument("--host", default=None, help="default: ui.host (local only)")
    u.add_argument("--port", type=int, default=None, help="default: ui.port")
    return ap


def _cfg(args):
    from testcase_gen.agent.config import load_config
    cfg = load_config(args.config)
    overrides = {}
    if args.knowledge:
        overrides["knowledge"] = args.knowledge
    if args.out:
        overrides["out"] = args.out
    cfg = cfg.with_paths(**overrides) if overrides else cfg
    source = getattr(args, "source", None) or ("jira" if getattr(args, "jql", None) else None)
    if source:
        cfg = cfg.with_overrides({"input": {"source": source}})
    storage = getattr(args, "storage", None)
    if storage:
        cfg = cfg.with_overrides({"storage": {"backend": storage}})
    target = getattr(args, "target", None)
    return cfg.with_overrides({"output": {"target": target}}) if target else cfg


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    from testcase_gen import cli
    return int(getattr(cli, f"cmd_{args.cmd.replace('-', '_')}")(args, _cfg(args)) or 0)


if __name__ == "__main__":
    sys.exit(main())
