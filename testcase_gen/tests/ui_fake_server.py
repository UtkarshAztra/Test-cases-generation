"""A UI app wired to fakes only (Jira session, LLM adapter, QMetry server). Used by the API and e2e tests.

Nothing real is called. Secret values are made-up canaries so tests can check they never leak.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

from testcase_gen.agent import config as C
from testcase_gen.agent import jira_source as js
from testcase_gen.agent import qmetry as Q
from testcase_gen.agent import read_story as rs
from testcase_gen.tests.conftest import PKG
from testcase_gen.tests.test_jira_source import JIRA_FILE, FakeSession, jira_v3_issue
from testcase_gen.tests.test_pipeline import fake_for
from testcase_gen.tests.test_qmetry import API_KEY, BASE, FakeQMetry

CANARY = {"JIRA_URL": "https://canary-host.example.test", "JIRA_ID": "canary-user@example.test",
          "JIRA_API_TOKEN": "jira-CANARY-token-7f3a9", "QMETRY_BASE_URL": BASE, "QMETRY_API_KEY": API_KEY}


def set_env(setenv=None) -> None:
    setenv = setenv or os.environ.__setitem__
    for k, v in CANARY.items():
        setenv(k, v)
    C._ENV_LOADED = True


def kan_issues(updated="2026-12-01T10:00:00.000+0000") -> dict:
    file_issues = {i["key"]: i for i in rs.load_jira(JIRA_FILE)["issues"]}
    out = {}
    for n in range(4, 9):
        i = jira_v3_issue(file_issues[f"AUR-{200 + n - 3}"], f"KAN-{n}")
        i["fields"].update(status={"name": "To Do"}, updated=updated)
        out[f"KAN-{n}"] = i
    return out


class World:
    """Everything a test needs: cfg, app, and handles on the fakes."""

    def __init__(self, tmp: Path, *, push: bool = True, issues: dict | None = None, slow: float = 0.0,
                 store=None):
        """`store`: a database-like store (tests' MemoryStore); the world then runs in storage.backend =
        postgres with that store. The caller patches storage.get_store to return it (see `use_store`)."""
        from testcase_gen.ui.server import create_app
        kroot = tmp / "knowledge"
        if not kroot.exists():
            shutil.copytree(PKG / "knowledge", kroot)
        over = {"llm": {"provider": "fake"}, "output": {"target": "qmetry"}, "ui": {"push_enabled": push},
                "qmetry": {"priority_map": {"Critical": "Blocker"}, "status_map": {"New": "To Do"},
                           "create_missing_labels": True}}
        if store is not None:
            over["storage"] = {"backend": "postgres"}
        self.store = store
        self.cfg = C.load_config(overrides=over).with_paths(out=tmp / "out", knowledge=kroot)
        self.issues = issues if issues is not None else kan_issues()
        self.jira_session = FakeSession(self.issues, names={"summary": "Summary", "description": "Description",
                                                            "labels": "Labels"})
        self.jira = js.JiraClient(CANARY["JIRA_URL"], CANARY["JIRA_ID"], CANARY["JIRA_API_TOKEN"],
                                  session=self.jira_session)
        self.qm = FakeQMetry()
        self.qclient = Q.client_from_config(self.cfg, session=self.qm, allow_writes=True)
        to_internal = {f"KAN-{n}": f"AUR-{200 + n - 3}" for n in range(4, 9)}

        def adapter(cfg, _slow=slow):
            # the job knows its story only through the LLM calls; pick the fake by the running job
            from testcase_gen.tests.test_ui_jobs import Slow
            jobs = self.app.state.jobs
            running = [j for j in jobs.jobs.values() if j["kind"] == "generate" and j["state"] in ("queued", "running")]
            key = running[-1]["internal_key"] if running else "AUR-205"
            f = fake_for(key)
            return Slow(f, _slow) if _slow else f

        self.to_internal = to_internal
        self.app = create_app(self.cfg, jira_client=self.jira, qmetry_client=self.qclient, adapter_factory=adapter,
                              jira_exists=None)


def use_store(monkeypatch, store, kroot: Path | None = None):
    """Make every get_store() call return `store` (a MemoryStore) and load knowledge/decisions into it."""
    import testcase_gen.storage as ST
    import testcase_gen.ui.server as SV
    monkeypatch.setattr(ST, "get_store", lambda cfg, **k: store)
    monkeypatch.setattr(SV, "get_store", lambda cfg, **k: store)
    if kroot is not None:
        store.import_knowledge(kroot)
