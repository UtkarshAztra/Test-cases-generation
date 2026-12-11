"""`testcase-gen db migrate | check | import | export` (plan 05 T8, T13-T15).

import: the current out/ (case files and history, steps, traces, commit logs, QMetry map, UI state) and
knowledge/decisions (questions, decisions, ID registry) into the database. Files are read as text and stored
verbatim (`json` columns keep the text), so `export` writes the same bytes back. Nothing under out/ or
knowledge/ is changed or removed.
export: the database back to the files layout under exports/<stamp>/ (or --to DIR); also renders the review
markdown and the Excel workbook from the saved case files.
check: reachable, local only, migrated, row counts, and no registered secret value stored in plain text.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from testcase_gen.agent.config import REPO_ROOT

from . import StorageDown, StorageError, pg_settings

STEP_RE = re.compile(r"^[0-9]-[a-z0-9-]+$")
HIST_RE = re.compile(r"^(\d{8}T\d{6})(\d*)-testcases\.json$")
DECISION_FILES = ("decisions/decisions.json", "decisions/decisions.md")
KNOWLEDGE_RAW = DECISION_FILES + ("decisions/questions.json", "decisions/questions.md", "decisions/id_registry.json")


def _text(p: Path) -> str:
    """The file's exact text (line endings kept)."""
    return p.read_bytes().decode("utf-8")


def _store(cfg):
    from .pg import get_pg_store
    return get_pg_store(cfg)


def run(action: str, args, cfg, *, out=print, wait_s: int = 0) -> int:
    try:
        if action == "migrate":
            return do_migrate(cfg, out=out, wait_s=wait_s)
        st = _store(cfg)
        st.check()
        if action == "check":
            return do_check(st, out=out)
        if action == "import":
            return do_import(st, cfg, out=out, replace=bool(getattr(args, "replace", False)))
        if action == "export":
            return do_export(st, cfg, out=out, to=getattr(args, "to", None))
    except StorageError as e:
        out(f"STOPPED: {e.message}")
        return 2
    raise ValueError(action)


def do_migrate(cfg, *, out=print, wait_s: int = 0) -> int:
    import time

    from .pg import connect, migrate
    s = pg_settings(cfg)
    end = time.monotonic() + wait_s
    while True:
        try:
            conn = connect(s)
            break
        except StorageDown:
            if time.monotonic() >= end:
                raise
            time.sleep(1)
    try:
        done = migrate(conn)
        ver = conn.run("SELECT max(version) FROM schema_version")[0][0]
    finally:
        conn.close()
    out(f"Schema at version {ver}" + (f" (applied {', '.join(map(str, done))})" if done else " (nothing to apply)"))
    return 0


def do_check(st, *, out=print) -> int:
    ok = True
    addr = st.server_address()
    out(f"Connected: {st.settings.safe_url()} (namespace {st.ns})")
    ver = st._run("SELECT max(version) FROM schema_version")[0][0]
    out(f"Schema version: {ver}")
    if st.settings.host not in ("127.0.0.1", "localhost", "::1"):
        out("FAIL: the database host is not local")
        ok = False
    out(f"Server address seen by the database: {addr or 'local socket'} (port published on 127.0.0.1 only)")
    for t, n in st.counts().items():
        out(f"  {t:<20} {n}")
    stale = st.mark_stale_runs(3600)
    if stale:
        out(f"Marked {stale} run(s) left 'running' for over an hour as 'stopped'.")
    from testcase_gen.agent.trace import _SECRETS
    vals = {k: v for k, v in dict(_SECRETS).items() if v and len(v) >= 6}
    hits = st.scan_for(vals)
    if hits:
        ok = False
        for name, t, c, n in hits:
            out(f"FAIL: secret {name} found in plain text in {t}.{c} ({n} rows)")
    else:
        out(f"Secret scan: none of the {len(vals)} registered secret values is stored in plain text")
    out("check: OK" if ok else "check: FAILED")
    return 0 if ok else 1


# ---------------------------------------------------------------------------------------------- import
def _hist_ts(name: str) -> str | None:
    m = HIST_RE.match(name)
    if not m:
        return None
    return datetime.strptime(m.group(1), "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc).isoformat()


def _insert_version(st, story, text, source, run_id, saved_at):
    from testcase_gen.ui.store import content_version
    doc = json.loads(text)
    rows = st._run("SELECT COALESCE(max(version_no), 0) FROM case_file_versions WHERE ns=:ns AND story=:st",
                   st=story)
    st._run("INSERT INTO case_file_versions (ns, story, version_no, content_version, saved_at, source, run_id, doc) "
            "VALUES (:ns, :st, :v, :cv, COALESCE(CAST(:sa AS timestamptz), now()), :src, :r, CAST(:d AS json))",
            st=story, v=rows[0][0] + 1, cv=content_version(doc.get("test_cases") or []), sa=saved_at, src=source,
            r=run_id, d=text)


def _import_run(st, story, run_id, lines, *, jira):
    recs = [json.loads(x) for x in lines]
    ts = [r.get("ts") for r in recs if r.get("ts")]
    model = next((r.get("model") for r in recs if r.get("model")), None)
    calls = [r for r in recs if r.get("step") != "event" and not r.get("replayed")]
    status = "done"
    for r in recs:
        if r.get("step") == "event" and r.get("event") in ("run_failed", "failed"):
            status = "failed"
    st._run("INSERT INTO runs (ns, run_id, kind, story, jira_key, status, started_at, ended_at, model, source, "
            "llm_calls, failed_attempts, input_tokens, output_tokens, note) VALUES (:ns, :r, 'generate', :st, :jk, "
            ":s, COALESCE(CAST(:t0 AS timestamptz), now()), CAST(:t1 AS timestamptz), :m, 'import', :n, :f, :i, :o, "
            "'imported from out/')",
            r=run_id, st=story, jk=jira, s=status, t0=ts[0] if ts else None, t1=ts[-1] if ts else None, m=model,
            n=len(calls), f=sum(1 for r in calls if r.get("ok") is False),
            i=sum(int(r.get("input_tokens") or 0) for r in calls), o=sum(int(r.get("output_tokens") or 0) for r in calls))
    for i, line in enumerate(lines, 1):
        st.insert_trace_line(run_id, story, i, line)


def do_import(st, cfg, *, out=print, replace: bool = False) -> int:
    out_dir, kdir = Path(cfg.out_dir), Path(cfg.knowledge_dir)
    counts = st.counts()
    if any(counts[t] for t in ("case_file_versions", "runs", "questions", "decisions")):
        if not replace:
            out(f"STOPPED: namespace {st.ns!r} already holds data ({counts['case_file_versions']} case-file versions, "
                f"{counts['runs']} runs). Run `testcase-gen db import --replace` to clear this namespace and import "
                "again (out/ and knowledge/ are not touched).")
            return 2
        st.wipe_namespace()
    jira_map = ((cfg.to_dict().get("jira") or {}).get("key_map") or {})
    summary = {"stories": 0, "case_versions": 0, "runs": 0, "trace_lines": 0, "steps": 0, "commit_lines": 0}
    with st._tx():
        st.start_run("import", None, run_id=f"import-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
                     meta={"out": out_dir.name, "knowledge": kdir.name})
        for sdir in sorted(p for p in out_dir.iterdir() if p.is_dir() and not p.name.startswith("_")):
            story = sdir.name
            case_file = sdir / f"{story}-testcases.json"
            trace_files = sorted((sdir / "trace").glob("*.jsonl")) if (sdir / "trace").is_dir() else []
            if not case_file.exists() and not trace_files:
                continue
            summary["stories"] += 1
            last_run = None
            for tf in trace_files:
                lines = [ln.rstrip("\r") for ln in _text(tf).split("\n") if ln.strip()]
                _import_run(st, story, tf.stem, lines, jira=jira_map.get(story))
                summary["runs"] += 1
                summary["trace_lines"] += len(lines)
                last_run = tf.stem
            hist = sorted((sdir / "history").glob("*-testcases.json")) if (sdir / "history").is_dir() else []
            for h in hist:
                _insert_version(st, story, _text(h), "import", None, _hist_ts(h.name))
                summary["case_versions"] += 1
            if case_file.exists():
                _insert_version(st, story, _text(case_file), "import", last_run, None)
                summary["case_versions"] += 1
            for sp in sorted((sdir / "steps").glob("*.json")) if (sdir / "steps").is_dir() else []:
                if not STEP_RE.match(sp.stem):
                    continue
                run_id = last_run or f"import-{story}"
                if last_run is None and not st._run("SELECT 1 FROM runs WHERE ns=:ns AND run_id=:r", r=run_id):
                    st._run("INSERT INTO runs (ns, run_id, kind, story, status, source, note) VALUES (:ns, :r, "
                            "'import', :st, 'done', 'import', 'steps without a trace')", r=run_id, st=story)
                st._run("INSERT INTO step_outputs (ns, run_id, name, story, body) VALUES (:ns, :r, :n, :st, "
                        "CAST(:b AS json))", r=run_id, n=sp.stem, st=story, b=_text(sp))
                summary["steps"] += 1
            rv = sdir / f"{story}-review.md"
            if rv.exists():
                st.save_out_file(f"{story}/{rv.name}", story, rv.read_bytes(), last_run)
            cl = sdir / "commit-log.jsonl"
            if cl.exists():
                for ln in _text(cl).split("\n"):
                    if ln.strip():
                        st.audit(story, json.loads(ln.rstrip("\r")))
                        summary["commit_lines"] += 1
        for cf in sorted((out_dir / "changes").glob("*-changes.md")) if (out_dir / "changes").is_dir() else []:
            m = re.match(r"^\d{4}-\d{2}-\d{2}-(.+)-changes\.md$", cf.name)
            st.save_out_file(f"changes/{cf.name}", m.group(1) if m else "", cf.read_bytes())
        map_name = (cfg.to_dict().get("qmetry") or {}).get("map_file") or "qmetry-map.json"
        if (out_dir / map_name).exists():
            st._run("INSERT INTO qmetry_map (ns, doc) VALUES (:ns, CAST(:d AS json))", d=_text(out_dir / map_name))
        for name, fn in (("jobs", "jobs.json"), ("stories_cache", "stories.json")):
            p = out_dir / "_ui" / fn
            if p.exists():
                st._run("INSERT INTO ui_state (ns, name, doc) VALUES (:ns, :n, CAST(:d AS json))", n=name, d=_text(p))
        ddir = kdir / "decisions"
        qs = json.loads(_text(ddir / "questions.json")) if (ddir / "questions.json").exists() else []
        ds = json.loads(_text(ddir / "decisions.json")) if (ddir / "decisions.json").exists() else []
        st.save_questions(qs)
        raw = {rel: (kdir / rel).read_bytes() for rel in KNOWLEDGE_RAW if (kdir / rel).exists()}
        st.save_decisions(ds, raw_files={k: v for k, v in raw.items() if k in DECISION_FILES})
        for rel in ("decisions/questions.json", "decisions/questions.md", "decisions/id_registry.json"):
            if rel in raw:
                st._run("INSERT INTO knowledge_files (ns, rel, body) VALUES (:ns, :rel, :b) ON CONFLICT (ns, rel) "
                        "DO UPDATE SET body=EXCLUDED.body", rel=rel, b=raw[rel])
        if (ddir / "id_registry.json").exists():
            st._run("INSERT INTO id_registry (ns, doc) VALUES (:ns, CAST(:d AS json))", d=_text(ddir / "id_registry.json"))
        summary.update(questions=len(qs), decisions=len(ds))
    st._run("UPDATE runs SET status='done', ended_at=now() WHERE ns=:ns AND kind='import' AND status='running'")
    out("Imported: " + ", ".join(f"{k} {v}" for k, v in summary.items()))
    out("out/ and knowledge/ were read only; nothing there was changed.")
    return 0


# ---------------------------------------------------------------------------------------------- export
def _w(p: Path, data: str | bytes) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))


def export_tree(st, cfg, dest: Path) -> dict:
    """Write the database back as the files layout under dest/out and dest/knowledge."""
    from testcase_gen.agent import export as E
    from testcase_gen.agent.result import StoryResult
    o, k = dest / "out", dest / "knowledge"
    n = {"stories": 0, "files": 0}
    results = []
    for story in st.stories():
        sdir = o / story
        versions = st.version_docs(story)
        if versions:
            for no, _src, text in versions[:-1]:
                _w(sdir / "history" / f"v{no:04d}-testcases.json", text)
            _w(sdir / f"{story}-testcases.json", versions[-1][2])
            doc = json.loads(versions[-1][2])
            r = StoryResult.from_testcase_file(doc)
            if st.out_file(f"{story}/{story}-review.md") is None:
                E.write_review(r, sdir)  # no saved report (older data): rebuild it from the case file
            results.append((story, r))
        trace: dict[str, list[str]] = {}
        for run_id, _seq, line in st.trace_lines(story):
            trace.setdefault(run_id, []).append(line)
        for run_id, lines in trace.items():
            _w(sdir / "trace" / f"{run_id}.jsonl", "".join(x + os.linesep for x in lines))
        for name, body in st._run("SELECT DISTINCT ON (name) name, body::text FROM step_outputs WHERE ns=:ns AND "
                                  "story=:st ORDER BY name, id DESC", st=story):
            _w(sdir / "steps" / f"{name}.json", body)
        log = st.commit_log(story)
        if log:
            lines = st._run("SELECT record::text FROM commit_log WHERE ns=:ns AND story=:st ORDER BY id", st=story)
            _w(sdir / "commit-log.jsonl", "".join(r[0] + os.linesep for r in lines))
        n["stories"] += 1
    for story, r in results:
        E.write_xlsx([r], o / story / f"{story}-testcases.xlsx")
    if results:
        E.write_xlsx([r for _s, r in results], o / "aurora-testcases.xlsx")
    for rel, body in st.out_files():
        _w(o / rel, body)
    m = st._run("SELECT doc::text FROM qmetry_map WHERE ns=:ns")
    if m:
        _w(o / ((cfg.to_dict().get("qmetry") or {}).get("map_file") or "qmetry-map.json"), m[0][0])
    for name, fn in (("jobs", "jobs.json"), ("stories_cache", "stories.json")):
        rows = st._run("SELECT doc::text FROM ui_state WHERE ns=:ns AND name=:n", n=name)
        if rows:
            _w(o / "_ui" / fn, rows[0][0])
    raw = {rel: bytes(b) for rel, b in st._run("SELECT rel, body FROM knowledge_files WHERE ns=:ns")}
    for rel, body in raw.items():
        _w(k / rel, body)
    n["files"] = sum(1 for p in dest.rglob("*") if p.is_file())
    return n


def do_export(st, cfg, *, out=print, to=None) -> int:
    exports = (cfg.to_dict().get("storage") or {}).get("postgres", {}).get("exports") or "exports"
    dest = Path(to) if to else REPO_ROOT / exports / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    from testcase_gen.agent.config import load_config
    default = load_config()
    real = {Path(x).resolve() for x in (cfg.out_dir, cfg.knowledge_dir, default.out_dir, default.knowledge_dir)}
    if any(dest.resolve() == r or r in dest.resolve().parents or dest.resolve() in r.parents for r in real):
        out(f"STOPPED: export folder {dest} overlaps out/ or knowledge/; pick another folder.")
        return 2
    if dest.exists() and any(dest.iterdir()):
        out(f"STOPPED: export folder {dest} is not empty.")
        return 2
    n = export_tree(st, cfg, dest)
    out(f"Exported {n['stories']} stories, {n['files']} files to {dest}")
    return 0
