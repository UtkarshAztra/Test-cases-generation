"""MemoryStore: a database-like Store kept in memory, for tests only.

It follows the contract the Postgres store must meet (plan 05: runs, trace rows, steps per run, case file
versions, map, commit log, questions, decisions, registry, exact decisions bytes), so the `postgres`-mode
code paths can be tested without Docker. `kind = "postgres"` makes callers take their database branch.
"""
from __future__ import annotations

import copy
import json
import os
from datetime import datetime, timezone

from testcase_gen.agent import schemas
from testcase_gen.agent.trace import new_run_id, redact

KEEP = ("step", "attempt", "ok", "latency_s", "input_tokens", "output_tokens", "ts", "replayed")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class _Sink:
    def __init__(self, store, run_id, story):
        self.store, self.run_id, self.story, self.records = store, run_id, story, 0
        self.closed = False

    def write(self, record: dict) -> None:
        rec = {"run_id": self.run_id, "ts": _now(), **record}
        rec = json.loads(redact(json.dumps(rec, ensure_ascii=False, default=str)))
        self.store.trace_rows.append({"story": self.story, **rec})
        self.records += 1

    def close(self) -> None:
        self.closed = True


class MemoryStore:
    kind = "postgres"

    def __init__(self):
        self.runs: dict[str, dict] = {}
        self.trace_rows: list[dict] = []
        self.steps: dict[tuple[str, str], dict] = {}          # (run_id, name) -> {story, body, seq}
        self.versions: dict[str, list[dict]] = {}             # story -> [{doc, source, run_id, saved_at}]
        self.map: dict | None = None
        self.commit_log: list[dict] = []
        self.qs: list[dict] = []
        self.ds: list[dict] = []
        self.ds_files: dict[str, bytes] | None = None
        self.reg: dict = {}
        self.ui: dict = {}
        self._seq = 0
        self.down = False

    def check(self):
        if self.down:
            from testcase_gen.storage import StorageDown
            raise StorageDown()

    # runs
    def start_run(self, kind, story, *, run_id=None, meta=None):
        run_id = run_id or new_run_id()
        for r in self.runs.values():
            if r["story"] == story and r["status"] == "running":
                r["status"] = "stopped"
        self.runs[run_id] = {"kind": kind, "story": story, "status": "running", "meta": dict(meta or {}),
                             "seq": len(self.runs)}
        return run_id

    def finish_run(self, run_id, status, totals=None):
        self.runs[run_id].update(status=status, totals=dict(totals or {}))

    # trace
    def trace(self, run_id, story):
        return _Sink(self, run_id, story)

    def replay_index(self, story):
        from testcase_gen.agent.resume import ReplayIndex
        rows = [{k: v for k, v in r.items() if k != "story"} for r in self.trace_rows if r["story"] == story]
        return ReplayIndex.from_records(rows) if rows else None

    def trace_runs(self, story):
        by_run: dict[str, list] = {}
        for r in self.trace_rows:
            if r["story"] == story and r.get("step") != "event":
                by_run.setdefault(r["run_id"], []).append({k: r[k] for k in KEEP if k in r})
        return [{"run_id": k, "lines": v} for k, v in sorted(by_run.items(), reverse=True)]

    # steps
    def save_step(self, run_id, story, name, obj):
        self._seq += 1
        body = json.loads(redact(json.dumps(obj, ensure_ascii=False, indent=1, default=str)))
        self.steps[(run_id, name)] = {"story": story, "body": body, "seq": self._seq}

    def load_step(self, story, name):
        hits = [v for (rid, n), v in self.steps.items() if n == name and v["story"] == story]
        return copy.deepcopy(max(hits, key=lambda v: v["seq"])["body"]) if hits else None

    def load_steps(self, story):
        names = {n for (_, n), v in self.steps.items() if v["story"] == story}
        want = [n for n in ("2-ui-map", "4-cases-written") if n in names]
        want += sorted(n for n in names if n.startswith(("5-review-round-", "5-cases-fixed-round-")))
        return {n: self.load_step(story, n) for n in want}

    # case files
    def load_case_file(self, story):
        v = self.versions.get(story)
        return copy.deepcopy(v[-1]["doc"]) if v else None

    def save_case_file(self, story, data, source, *, history=True, run_id=None):
        from testcase_gen.ui.store import content_version
        data = copy.deepcopy(data)
        version = content_version(data.get("test_cases") or [])
        errs = schemas.validate("test_case_file", data)
        if errs:
            raise ValueError(errs[:3])
        rows = self.versions.setdefault(story, [])
        row = {"doc": data, "source": source, "run_id": run_id, "saved_at": _now()}
        if rows and not history:
            rows[-1] = row
        else:
            rows.append(row)
        return version

    def case_files(self, stories=None):
        return [copy.deepcopy(v[-1]["doc"]) for k, v in sorted(self.versions.items())
                if v and (stories is None or k in set(stories))]

    def history(self, story):
        return [copy.deepcopy(v["doc"]) for v in reversed(self.versions.get(story, [])[:-1])]

    # UI state
    def ui_state(self, name):
        return copy.deepcopy(self.ui.get(name))

    def save_ui_state(self, name, doc):
        self.ui[name] = copy.deepcopy(doc)

    # QMetry map, commit log
    def load_map(self, default):
        return copy.deepcopy(self.map) if self.map is not None else default

    def save_map(self, m):
        self.map = copy.deepcopy(m)

    def audit(self, story, rec):
        self.commit_log.append({"story": story, **json.loads(redact(json.dumps(rec, ensure_ascii=False)))})

    # questions, decisions, registry
    def questions(self):
        return copy.deepcopy(self.qs)

    def save_questions(self, qs):
        self.qs = copy.deepcopy(qs)

    def decisions(self):
        return copy.deepcopy(self.ds)

    def save_decisions(self, ds):
        from testcase_gen.agent.human_loop import render_decisions_md
        self.ds = copy.deepcopy(ds)
        nl = os.linesep
        self.ds_files = {"decisions/decisions.json": json.dumps(ds, indent=2, ensure_ascii=False).replace("\n", nl).encode(),
                         "decisions/decisions.md": render_decisions_md(ds).replace("\n", nl).encode()}

    def registry(self):
        return dict(self.reg)

    def save_registry(self, reg):
        self.reg = dict(reg)

    def decisions_files(self):
        return dict(self.ds_files) if self.ds_files is not None else {}

    def delete_ui_state(self, name):
        self.ui.pop(name, None)

    def import_knowledge(self, kroot):
        """What `db import` does for knowledge/decisions/: rows plus the exact file bytes."""
        d = kroot / "decisions"
        self.qs = json.loads((d / "questions.json").read_text(encoding="utf-8"))
        self.ds = json.loads((d / "decisions.json").read_text(encoding="utf-8"))
        self.reg = json.loads((d / "id_registry.json").read_text(encoding="utf-8"))
        self.ds_files = {f"decisions/{n}": (d / n).read_bytes() for n in ("decisions.json", "decisions.md")}
