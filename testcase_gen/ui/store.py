"""Files the UI reads and writes under paths.out: the story's test case file (with history) and job states."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

from testcase_gen.agent import schemas

from .errors import ApiError

KEY_RE = re.compile(r"^[A-Z][A-Z0-9]*-\d+$")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def check_key(key: str) -> str:
    if not isinstance(key, str) or not KEY_RE.match(key):
        raise ApiError("STORY_NOT_FOUND", "Story not found.", 404)
    return key


def write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def content_version(test_cases: list[dict]) -> str:
    blob = json.dumps(test_cases, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12]


def _db(cfg):
    """The database store in storage.backend = postgres; None in files mode (the code below, unchanged)."""
    from testcase_gen.storage import backend, get_store
    return get_store(cfg) if backend(cfg) != "files" else None


def story_dir(cfg, key: str) -> Path:
    return Path(cfg.out_dir) / check_key(key)


def testcases_path(cfg, key: str) -> Path:
    return story_dir(cfg, key) / f"{key}-testcases.json"


def load_testcases(cfg, key: str) -> dict | None:
    db = _db(cfg)
    if db is not None:
        d = db.load_case_file(check_key(key))
        if d is None:
            return None
        d.setdefault("ui", {})
        d["ui"]["version"] = content_version(d.get("test_cases") or [])
        return d
    p = testcases_path(cfg, key)
    if not p.exists():
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    d.setdefault("ui", {})
    d["ui"]["version"] = content_version(d.get("test_cases") or [])
    return d


def save_testcases(cfg, key: str, data: dict, source: str, *, history: bool = True) -> str:
    """Validate, keep the current file in history/ (unless history=False), write the new one. Returns the version."""
    data = dict(data)
    version = content_version(data.get("test_cases") or [])
    data["ui"] = {"version": version, "saved_at": now(), "source": source}
    errs = schemas.validate("test_case_file", data)
    if errs:
        raise ApiError("INVALID_CASES", "The test case file is not valid.", 422,
                       fields=[{"case": None, "path": "", "message": e} for e in errs[:10]])
    db = _db(cfg)
    if db is not None:  # earlier versions are kept as rows; history=False replaces the newest one
        db.save_case_file(check_key(key), data, source, history=history)
        return version
    p = testcases_path(cfg, key)
    if history and p.exists():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        h = p.parent / "history" / f"{stamp}-testcases.json"
        h.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, h)
    write_atomic(p, json.dumps(data, ensure_ascii=False, indent=2))
    return version


def jobs_path(cfg) -> Path:
    return Path(cfg.out_dir) / "_ui" / "jobs.json"


def load_job_states(cfg) -> dict:
    db = _db(cfg)
    if db is not None:
        return db.ui_state("jobs") or {}
    p = jobs_path(cfg)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save_job_state(cfg, job: dict) -> None:
    states = load_job_states(cfg)
    keep = {k: job[k] for k in ("job_id", "kind", "key", "internal_key", "state", "error", "started_at", "ended_at")
            if k in job}
    states[job["internal_key"]] = keep
    db = _db(cfg)
    if db is not None:
        db.save_ui_state("jobs", states)
        return
    write_atomic(jobs_path(cfg), json.dumps(states, ensure_ascii=False, indent=1))


STEP_NAME = re.compile(r"^[0-9]-[a-z0-9-]+$")


def load_step(cfg, key: str, name: str):
    """One saved generate step (out/<key>/steps/<name>.json), or None if missing/bad. Read-only."""
    if not isinstance(name, str) or not STEP_NAME.match(name):
        return None
    db = _db(cfg)
    if db is not None:
        return db.load_step(check_key(key), name)
    p = story_dir(cfg, key) / "steps" / f"{name}.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def load_steps(cfg, key: str) -> dict:
    """The steps the review summary needs: the UI map, the cases written, and every review / fix round."""
    db = _db(cfg)
    if db is not None:
        return db.load_steps(check_key(key))
    d = story_dir(cfg, key) / "steps"
    names = ["2-ui-map", "4-cases-written"]
    if d.is_dir():
        names += sorted(p.stem for p in d.glob("5-*.json")
                        if p.stem.startswith(("5-review-round-", "5-cases-fixed-round-")))
    out = {}
    for n in names:
        v = load_step(cfg, key, n)
        if v is not None:
            out[n] = v
    return out


def agent_baseline(cfg, key: str, data: dict) -> dict | None:
    """The cases as the agent wrote them for this run ({id: case}), or None when they can't be found.

    The current file when it was saved by the agent; otherwise the newest history copy saved by the agent
    for the same run (same `note`, which carries the run id). Read-only."""
    data = data or {}
    if (data.get("ui") or {}).get("source", "agent") == "agent":
        return {c["id"]: c for c in data.get("test_cases") or [] if isinstance(c, dict) and c.get("id")}
    db = _db(cfg)
    if db is not None:  # earlier versions, newest first: the same rule as the history/ copies below
        for old in db.history(check_key(key)):
            if (old.get("ui") or {}).get("source") == "agent" and old.get("note") == data.get("note"):
                return {c["id"]: c for c in old.get("test_cases") or [] if isinstance(c, dict) and c.get("id")}
        return None
    h = story_dir(cfg, key) / "history"
    if not h.is_dir():
        return None
    for p in sorted(h.glob("*-testcases.json"), key=lambda p: p.name, reverse=True):
        try:
            old = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (old.get("ui") or {}).get("source") == "agent" and old.get("note") == data.get("note"):
            return {c["id"]: c for c in old.get("test_cases") or [] if isinstance(c, dict) and c.get("id")}
    return None


# Only these trace fields are ever read for the dashboard: never prompts, responses or errors.
TRACE_KEEP = ("step", "attempt", "ok", "latency_s", "input_tokens", "output_tokens", "ts", "replayed")
_TRACE_CACHE: dict[str, tuple[int, int, dict]] = {}


def _read_trace(p: Path) -> dict:
    lines = []
    with open(p, encoding="utf-8") as fh:
        for raw in fh:
            try:
                rec = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(rec, dict) or rec.get("step") == "event":
                continue
            lines.append({k: rec[k] for k in TRACE_KEEP if k in rec})
    return {"run_id": p.stem, "lines": lines}


def trace_runs(cfg, key: str) -> list[dict]:
    """One record per generate run (out/<key>/trace/<run_id>.jsonl), newest first, with only TRACE_KEEP
    fields per LLM call. Cached in memory by (size, mtime) so unchanged files are not re-read. Read-only."""
    db = _db(cfg)
    if db is not None:
        return db.trace_runs(check_key(key))
    d = story_dir(cfg, key) / "trace"
    if not d.is_dir():
        return []
    out = []
    for p in d.glob("*.jsonl"):
        try:
            st = p.stat()
            hit = _TRACE_CACHE.get(str(p))
            if hit and hit[0] == st.st_size and hit[1] == st.st_mtime_ns:
                rec = hit[2]
            else:
                rec = _read_trace(p)
                _TRACE_CACHE[str(p)] = (st.st_size, st.st_mtime_ns, rec)
        except OSError:
            continue
        out.append({"run_id": rec["run_id"], "lines": [dict(x) for x in rec["lines"]]})
    return sorted(out, key=lambda r: r["run_id"], reverse=True)
