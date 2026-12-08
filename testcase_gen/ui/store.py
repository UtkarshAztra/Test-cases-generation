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


def story_dir(cfg, key: str) -> Path:
    return Path(cfg.out_dir) / check_key(key)


def testcases_path(cfg, key: str) -> Path:
    return story_dir(cfg, key) / f"{key}-testcases.json"


def load_testcases(cfg, key: str) -> dict | None:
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
    p = jobs_path(cfg)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save_job_state(cfg, job: dict) -> None:
    states = load_job_states(cfg)
    keep = {k: job[k] for k in ("job_id", "kind", "key", "internal_key", "state", "error", "started_at", "ended_at")
            if k in job}
    states[job["internal_key"]] = keep
    write_atomic(jobs_path(cfg), json.dumps(states, ensure_ascii=False, indent=1))
