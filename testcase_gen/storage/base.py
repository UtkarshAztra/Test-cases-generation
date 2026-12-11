"""The storage contract every backend meets (spec improvements/postgres-storage/05 §5.5).

All methods take internal story keys (AUR-201). Documents are the same JSON shapes the files hold today,
so readers do not change. Backends redact before they save, exactly as the file writers do.
"""
from __future__ import annotations

from typing import Any, Iterable, Protocol


class TraceSink(Protocol):
    run_id: str
    records: int

    def write(self, record: dict) -> None: ...

    def close(self) -> None: ...


class ReplaySource(Protocol):
    size: int

    def take(self, step: str, model: str, messages: list[dict]) -> dict | None: ...


class Store(Protocol):
    kind: str          # "files" | "postgres"

    def check(self) -> None:
        """Raise storage.StorageDown when the backend can't be used. Called before any LLM call."""

    # ---- runs
    def start_run(self, kind: str, story: str | None, *, run_id: str | None = None,
                  meta: dict | None = None) -> str: ...

    def finish_run(self, run_id: str, status: str, totals: dict | None = None) -> None: ...

    # ---- trace
    def trace(self, run_id: str, story: str) -> TraceSink: ...

    def replay_index(self, story: str) -> ReplaySource | None: ...

    def trace_runs(self, story: str) -> list[dict]: ...

    # ---- steps
    def save_step(self, run_id: str, story: str, name: str, obj: Any) -> None: ...

    def load_step(self, story: str, name: str) -> Any: ...

    def load_steps(self, story: str) -> dict: ...

    # ---- case files (final output)
    def load_case_file(self, story: str) -> dict | None: ...

    def save_case_file(self, story: str, data: dict, source: str, *, history: bool = True,
                       run_id: str | None = None) -> str: ...

    def case_files(self, stories: Iterable[str] | None = None) -> list[dict]: ...

    def history(self, story: str) -> list[dict]:
        """Earlier versions of the story's case file, newest first (not the current one)."""

    # ---- UI state (job states, story list cache)
    def ui_state(self, name: str) -> Any: ...

    def save_ui_state(self, name: str, doc: Any) -> None: ...

    # ---- QMetry map and commit log
    def load_map(self, default: dict) -> dict: ...

    def save_map(self, m: dict) -> None: ...

    def audit(self, story: str, rec: dict) -> None: ...

    # ---- questions, decisions, case-id registry (knowledge/decisions bookkeeping)
    def questions(self) -> list[dict]: ...

    def save_questions(self, qs: list[dict]) -> None: ...

    def decisions(self) -> list[dict]: ...

    def save_decisions(self, ds: list[dict]) -> None: ...

    def registry(self) -> dict: ...

    def save_registry(self, reg: dict) -> None: ...

    def decisions_files(self) -> dict[str, bytes] | None:
        """Exact bytes of decisions/decisions.json and .md for knowledge_hash; None = read them from disk."""
