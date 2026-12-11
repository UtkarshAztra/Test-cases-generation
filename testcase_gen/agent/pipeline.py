"""Part A orchestration: read -> page model -> map -> plan -> write -> review loop -> export."""
from __future__ import annotations

import json
from pathlib import Path

from testcase_gen.agent import export, rules
from testcase_gen.agent.config import config_hash, register_all_secrets
from testcase_gen.agent.knowledge import Knowledge, knowledge_hash
from testcase_gen.agent.llm import get_client
from testcase_gen.agent.map_ui import map_ui
from testcase_gen.agent.page_model import build_page_model
from testcase_gen.agent.plan_cases import plan as make_plan
from testcase_gen.agent.read_story import load_jira, read_one
from testcase_gen.agent.result import StoryResult
from testcase_gen.agent.review_cases import review_loop
from testcase_gen.agent.trace import NullTrace, new_run_id
from testcase_gen.agent.write_cases import StoryCtx, load_registry, save_registry, write


def story_source(cfg) -> str:
    """'file' (default: paths.stories JSON) or 'jira' (live Jira, see agent.yaml `jira`)."""
    src = ((cfg.to_dict().get("input") or {}).get("source") or "file").lower()
    if src not in ("file", "jira"):
        raise ValueError(f"input.source must be 'file' or 'jira', not {src!r}")
    return src


def story_keys(cfg, jql: str | None = None) -> list[str]:
    if story_source(cfg) == "jira":
        from testcase_gen.agent import jira_source
        return jira_source.story_keys(cfg, jql)
    return [i["key"] for i in load_jira(cfg.path("stories")).get("issues", [])]


def read_story(cfg, story_key: str, *, knowledge_root, assumptions_only: bool = False,
               warnings: list | None = None) -> dict:
    """Story input from the configured source (raises read_story.InputStop the same way for both)."""
    if story_source(cfg) == "jira":
        from testcase_gen.agent import jira_source
        # old keys (AUR-201) are fetched as their Jira story (KAN-4) but keep the old key, so case
        # IDs and the eval / gold set stay the same
        jira_key = jira_source.story_key_map(cfg).get(story_key, story_key)
        story = jira_source.read_one(cfg, jira_key, knowledge_root=knowledge_root,
                                     assumptions_only=assumptions_only, warnings=warnings)
        return story if jira_key == story_key else {**story, "key": story_key}
    return read_one(cfg.path("stories"), story_key, knowledge_root=knowledge_root,
                    assumptions_only=assumptions_only, warnings=warnings)


def previous_file(out_dir: Path, key: str) -> Path:
    return Path(out_dir) / key / f"{key}-testcases.json"


def load_previous(out_dir: Path, key: str) -> dict | None:
    p = previous_file(out_dir, key)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def generate(story_key: str, cfg, *, dry_run: bool = False, client=None, assumptions_only: bool = False,
             out_dir: Path | None = None, run_id: str | None = None, resume: bool = False) -> StoryResult:
    """Run Part A for one story. Raises read_story.InputStop when the story can't be used.

    Each step's result is written to <out>/<story>/steps/ as soon as it exists (not in dry runs).
    resume=True answers LLM calls that were already made in an earlier, stopped run of this story
    from its trace on disk (see resume.py), so the story continues where it stopped.
    """
    from testcase_gen.storage import get_store
    register_all_secrets(cfg)
    out_dir = Path(out_dir or cfg.out_dir)
    store = get_store(cfg, out_dir=out_dir)
    store.check()  # before any LLM call: a missing database stops here, never half-way
    kroot = cfg.knowledge_dir
    kn = Knowledge(kroot, store=store)
    replay = store.replay_index(story_key) if resume and not dry_run else None  # before this run's trace exists
    if dry_run:
        run_id = run_id or new_run_id()
        trace = NullTrace()
    else:
        run_id = store.start_run("generate", story_key, run_id=run_id, meta={"model": cfg.llm.model})
        trace = store.trace(run_id, story_key)
    if client is None:
        client = get_client(cfg, trace)
    else:
        client.trace = trace
    client.start_story(story_key, trace, replay=replay)
    n_events = 0

    def save(name, obj):
        if dry_run:
            return
        store.save_step(run_id, story_key, name, obj)

    def log(kind, data):
        nonlocal n_events
        n_events += 1
        trace.write({"story": story_key, "step": "event", "event": kind, "data": data})

    warnings: list[str] = []
    mode = assumptions_only or cfg.generation.missing_page_doc == "assumptions_only"
    try:
        story = read_story(cfg, story_key, knowledge_root=kroot, assumptions_only=mode, warnings=warnings)
    except BaseException:
        if not dry_run:
            trace.close()
            store.finish_run(run_id, "stopped")
        raise
    settings = rules.load_settings()
    try:
        page_model = build_page_model(story, client, kn)
        save("1-page-model", page_model)
        ui_map = map_ui(page_model, story, kn, client, log=log)
        save("2-ui-map", ui_map)
        plan = make_plan(page_model, ui_map, story, kn, client, settings)
        save("3-plan", plan)
        prev = store.load_case_file(story_key)
        registry = load_registry(kroot, store=store)
        ctx = StoryCtx(story=story, page_model=page_model, ui_map=ui_map, plan=plan, kn=kn, settings=settings,
                       examples_per_case=int(cfg.generation.examples_per_case),
                       batch_size=int(cfg.generation.writer_batch_size),
                       previous=(prev or {}).get("test_cases", []), registry=registry)
        cases = write(plan, ctx, client)
        save("4-cases-written", cases)
        cases, rev, rounds, issues, open_flags = review_loop(cases, ctx, client, int(cfg.review.max_rounds), log=log,
                                                             save=lambda n, o: save(f"5-{n}", o))
    except BaseException:
        trace.close()
        if not dry_run:
            store.finish_run(run_id, "failed", _totals(client))
        raise
    trace.close()
    decisions = kn.decisions(story=story_key)
    removed_by_decision = [{"what": cid, "why": f"{d['id']}: {d['decided'][:160]}"}
                           for d in decisions for cid in (d.get("cases_affected") or {}).get("removed", [])
                           if cid.startswith(story_key)]
    not_applies = [{"what": t["type"], "why": t["why"]} for t in plan["ui_types"] if not t["applies"]]
    result = StoryResult(
        story=story, cases=cases, acs={a["id"]: a["text"] for a in story["acceptance_criteria"]},
        page_model=page_model, ui_map=ui_map, plan=plan, review=rev, review_rounds=rounds, issues=issues,
        open_flags=open_flags, not_written=removed_by_decision + not_applies,
        decisions_applied=[d["id"] for d in decisions],
        decision_texts={d["id"]: d["decided"] for d in decisions},
        warnings=warnings + page_model.get("warnings", []), questions=ui_map.get("questions", []),
        knowledge_hash=knowledge_hash(kroot, decisions_files=store.decisions_files()), config_hash=config_hash(cfg),
        prompt_hashes=dict(client.prompt_hashes), model=cfg.llm.model,
        note=f"Generated by TestCase-Gen agent (run {run_id}); {client.tokens_in} input / "
             f"{client.tokens_out} output tokens, {n_events} events.")
    if prev:
        from testcase_gen.agent.human_loop import diff_versions
        ch = diff_versions(prev.get("test_cases", []), cases)
        ch["decisions_new"] = sorted(set(result.decisions_applied) - set(prev.get("decisions_applied") or []))
        result.changes = ch
    result.exit_code = 1 if issues else 0  # type: ignore[attr-defined]
    result.run_id = run_id  # type: ignore[attr-defined]
    if not dry_run:
        save_registry(kroot, registry, store=store)
        store.finish_run(run_id, "issues" if issues else "done", _totals(client))
    return result


def _totals(client) -> dict:
    return {"input_tokens": getattr(client, "tokens_in", 0), "output_tokens": getattr(client, "tokens_out", 0)}


def all_results_in(out_dir: Path) -> list[StoryResult]:
    """Every story JSON already in out/ (for the combined workbook)."""
    res = []
    for p in sorted(Path(out_dir).glob("*/*-testcases.json")):
        res.append(StoryResult.from_testcase_file(json.loads(p.read_text(encoding="utf-8"))))
    return res


def export_results(results: list[StoryResult], cfg, out_dir: Path | None = None) -> list[Path]:
    """files: the case file, review report, change list and Excel under out/ (earlier version kept in history/).
    postgres: a new case file version in the database (earlier versions stay there) and no file at all;
    `testcase-gen db export` writes the files on demand (spec D4)."""
    from testcase_gen.storage import backend, get_store
    if backend(cfg) != "files":
        import tempfile
        store = get_store(cfg)
        for r in results:
            run_id = getattr(r, "run_id", None)
            store.save_case_file(r.key, export.case_file_doc(r), "agent", run_id=run_id)
            if hasattr(store, "save_out_file"):  # the rendered review / change list, as files mode writes them
                with tempfile.TemporaryDirectory(prefix="tcgen-render-") as tmp:
                    p = export.write_review(r, Path(tmp))
                    store.save_out_file(f"{r.key}/{p.name}", r.key, p.read_bytes(), run_id)
                    if r.changes:
                        from testcase_gen.agent.human_loop import write_change_list
                        c = write_change_list(r.key, {k: v for k, v in r.changes.items() if k != "decisions_new"},
                                              r.changes.get("decisions_new", []), Path(tmp))
                        store.save_out_file(f"changes/{c.name}", r.key, c.read_bytes(), run_id)
        return []
    out_dir = Path(out_dir or cfg.out_dir)
    extra = []
    for r in results:
        prev = previous_file(out_dir, r.key)
        if prev.exists():  # keep the previous version and write the change list
            old = json.loads(prev.read_text(encoding="utf-8"))
            hist = out_dir / r.key / "history" / f"{str(old.get('generated', 'old')).replace(':', '')}-testcases.json"
            hist.parent.mkdir(parents=True, exist_ok=True)
            hist.write_text(prev.read_text(encoding="utf-8"), encoding="utf-8")
            if r.changes:
                from testcase_gen.agent.human_loop import write_change_list
                extra.append(write_change_list(r.key, {k: v for k, v in r.changes.items() if k != "decisions_new"},
                                               r.changes.get("decisions_new", []), out_dir))
    cfg_no_combined = cfg.with_overrides({"excel": {"combined": False}})
    paths = export.export_all(results, cfg_no_combined, out_dir)
    if cfg.excel.combined:
        everything = {r.key: r for r in all_results_in(out_dir)}
        paths.append(export.write_xlsx([everything[k] for k in sorted(everything)], out_dir / cfg.excel.combined_name))
    return paths + extra
