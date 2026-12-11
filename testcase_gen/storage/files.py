"""FileStore: today's files under paths.out and knowledge/decisions/, behind the Store contract.

Behaviour is exactly what the agent did before the storage layer existed (same paths, same bytes, same
redaction). The UI-side readers stay in ui/store.py (files code, unchanged) and are reached from here
lazily, so there is one copy of each file format.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from testcase_gen.agent.trace import Trace, new_run_id, redact


def _write_json(path: Path, obj, indent: int = 2) -> None:
    path.write_text(json.dumps(obj, indent=indent, ensure_ascii=False), encoding="utf-8")


class FileStore:
    kind = "files"

    def __init__(self, out_dir, knowledge_dir, cfg=None):
        self.out_dir = Path(out_dir)
        self.knowledge_dir = Path(knowledge_dir)
        self.cfg = cfg

    # ------------------------------------------------------------------ helpers
    def story_dir(self, story: str) -> Path:
        return self.out_dir / story

    @property
    def decisions_dir(self) -> Path:
        return self.knowledge_dir / "decisions"

    def _cfg_for_ui(self):
        """ui/store functions take a cfg; give them one whose paths.out is this store's folder."""
        if self.cfg is None:
            from testcase_gen.agent.config import load_config
            self.cfg = load_config()
        if Path(self.cfg.out_dir) != self.out_dir:
            return self.cfg.with_paths(out=self.out_dir)
        return self.cfg

    def check(self) -> None:
        return None

    # ------------------------------------------------------------------ runs (no record in files)
    def start_run(self, kind: str, story: str | None, *, run_id: str | None = None, meta: dict | None = None) -> str:
        return run_id or new_run_id()

    def finish_run(self, run_id: str, status: str, totals: dict | None = None) -> None:
        return None

    # ------------------------------------------------------------------ trace
    def trace(self, run_id: str, story: str) -> Trace:
        return Trace(run_id, self.story_dir(story) / "trace" / f"{run_id}.jsonl")

    def replay_index(self, story: str):
        d = self.story_dir(story) / "trace"
        if not d.is_dir():
            return None
        from testcase_gen.agent.resume import ReplayIndex
        return ReplayIndex(d)

    def trace_runs(self, story: str) -> list[dict]:
        from testcase_gen.ui import store as S
        return S.trace_runs(self._cfg_for_ui(), story)

    # ------------------------------------------------------------------ steps
    def save_step(self, run_id: str, story: str, name: str, obj: Any) -> None:
        steps_dir = self.story_dir(story) / "steps"
        steps_dir.mkdir(parents=True, exist_ok=True)
        (steps_dir / f"{name}.json").write_text(redact(json.dumps(obj, ensure_ascii=False, indent=1, default=str)),
                                                encoding="utf-8")

    def load_step(self, story: str, name: str):
        from testcase_gen.ui import store as S
        return S.load_step(self._cfg_for_ui(), story, name)

    def load_steps(self, story: str) -> dict:
        from testcase_gen.ui import store as S
        return S.load_steps(self._cfg_for_ui(), story)

    # ------------------------------------------------------------------ case files
    def case_file_path(self, story: str) -> Path:
        return self.story_dir(story) / f"{story}-testcases.json"

    def load_case_file(self, story: str) -> dict | None:
        p = self.case_file_path(story)
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    def save_case_file(self, story: str, data: dict, source: str, *, history: bool = True,
                       run_id: str | None = None) -> str:
        """Write `data` as given (callers add the `ui` block), keeping the current file in history/ first."""
        import shutil
        from datetime import datetime, timezone
        from testcase_gen.ui import store as S
        p = self.case_file_path(story)
        if history and p.exists():
            h = p.parent / "history" / f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')}-testcases.json"
            h.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, h)
        S.write_atomic(p, json.dumps(data, ensure_ascii=False, indent=2))
        return S.content_version(data.get("test_cases") or [])

    def history(self, story: str) -> list[dict]:
        h = self.story_dir(story) / "history"
        out = []
        for p in sorted(h.glob("*-testcases.json"), key=lambda p: p.name, reverse=True) if h.is_dir() else []:
            try:
                out.append(json.loads(p.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
        return out

    # ------------------------------------------------------------------ UI state
    _UI_FILES = {"jobs": "jobs.json", "stories_cache": "stories.json"}

    def ui_state(self, name: str):
        p = self.out_dir / "_ui" / self._UI_FILES[name]
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    def save_ui_state(self, name: str, doc) -> None:
        from testcase_gen.ui import store as S
        S.write_atomic(self.out_dir / "_ui" / self._UI_FILES[name], json.dumps(doc, ensure_ascii=False, indent=1))

    def case_files(self, stories: Iterable[str] | None = None) -> list[dict]:
        """Every story's case file in out/, sorted by path (as the glob readers do today)."""
        want = set(stories) if stories is not None else None
        out = []
        for p in sorted(self.out_dir.glob("*/*-testcases.json")):
            d = json.loads(p.read_text(encoding="utf-8"))
            if want is None or d.get("story") in want:
                out.append(d)
        return out

    # ------------------------------------------------------------------ QMetry map and commit log
    def map_path(self) -> Path:
        name = "qmetry-map.json"
        if self.cfg is not None:
            name = (self.cfg.to_dict().get("qmetry") or {}).get("map_file") or name
        return self.out_dir / name

    def load_map(self, default: dict) -> dict:
        p = self.map_path()
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default

    def save_map(self, m: dict) -> Path:
        p = self.map_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(p)
        return p

    def audit(self, story: str, rec: dict) -> None:
        p = self.out_dir / story / "commit-log.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a", encoding="utf-8") as f:
            f.write(redact(json.dumps(rec, ensure_ascii=False)) + "\n")

    # ------------------------------------------------------------------ questions, decisions, registry
    def _load(self, name: str, default):
        p = self.decisions_dir / name
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default

    def questions(self) -> list[dict]:
        return self._load("questions.json", [])

    def save_questions(self, qs: list[dict]) -> None:
        from testcase_gen.agent.human_loop import render_questions_md
        self.decisions_dir.mkdir(parents=True, exist_ok=True)
        _write_json(self.decisions_dir / "questions.json", qs)
        (self.decisions_dir / "questions.md").write_text(render_questions_md(qs), encoding="utf-8")

    def decisions(self) -> list[dict]:
        return self._load("decisions.json", [])

    def save_decisions(self, ds: list[dict]) -> None:
        from testcase_gen.agent.human_loop import render_decisions_md
        self.decisions_dir.mkdir(parents=True, exist_ok=True)
        _write_json(self.decisions_dir / "decisions.json", ds)
        (self.decisions_dir / "decisions.md").write_text(render_decisions_md(ds), encoding="utf-8")

    def registry(self) -> dict:
        return self._load("id_registry.json", {})

    def save_registry(self, reg: dict) -> None:
        (self.decisions_dir / "id_registry.json").write_text(json.dumps(reg, indent=2), encoding="utf-8")

    def decisions_files(self) -> dict[str, bytes] | None:
        """None: knowledge_hash reads the decisions files from disk itself (files mode)."""
        return None


def same_file_tree(a: Path, b: Path) -> list[str]:  # pragma: no cover - debugging aid for the byte checks
    """Relative paths that differ between two folders (missing on one side or different bytes)."""
    fa = {p.relative_to(a).as_posix(): p for p in Path(a).rglob("*") if p.is_file()}
    fb = {p.relative_to(b).as_posix(): p for p in Path(b).rglob("*") if p.is_file()}
    diff = sorted(set(fa) ^ set(fb))
    diff += [k for k in sorted(set(fa) & set(fb)) if fa[k].read_bytes() != fb[k].read_bytes()]
    return diff


__all__ = ["FileStore", "same_file_tree"]
