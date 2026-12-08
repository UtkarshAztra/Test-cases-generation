"""No secret value leaks through the UI: responses, logs, files under out/, or the page."""
import logging
import time

import pytest
from fastapi.testclient import TestClient

from testcase_gen.agent.trace import clear_secrets
from testcase_gen.tests.ui_fake_server import CANARY, World, set_env

H = {"X-TCG-UI": "1"}
TOKENS = [CANARY["JIRA_API_TOKEN"], CANARY["QMETRY_API_KEY"], CANARY["JIRA_ID"]]
HOST = "canary-host.example.test"


def _poll(c, path):
    for _ in range(600):
        j = c.get(path).json()
        if j["state"] not in ("queued", "running"):
            return j
        time.sleep(0.05)
    raise AssertionError("not finished")


def test_no_secret_anywhere(tmp_path, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    set_env(monkeypatch.setenv)
    w = World(tmp_path)
    c = TestClient(w.app)
    bodies = []

    def call(method, path, **kw):
        r = getattr(c, method)(path, **kw)
        bodies.append((path, r.text))
        return r

    call("get", "/")
    call("get", "/api/health")
    call("get", "/api/meta")
    call("get", "/api/stories")
    call("get", "/api/stories/KAN-8")
    jid = call("post", "/api/stories/KAN-8/generate", json={"mode": "new"}, headers=H).json()["job_id"]
    bodies.append(("job", str(_poll(c, f"/api/jobs/{jid}"))))
    d = call("get", "/api/stories/KAN-8").json()
    cases = d["testcases"]["test_cases"]
    cases[0]["summary"] = "Edited"
    v = call("put", "/api/stories/KAN-8/cases", json={"base_version": d["testcases"]["version"], "test_cases": cases},
             headers=H).json()["version"]
    pv = call("post", "/api/stories/KAN-8/commit/preview", json={"version": v}, headers=H).json()
    cid = call("post", "/api/stories/KAN-8/commit", json={"code": pv["code"], "approve": True}, headers=H).json()["commit_id"]
    bodies.append(("commit", str(_poll(c, f"/api/commits/{cid}"))))
    # forced failures: Jira 401 and QMetry 401 (the fake checks the apiKey header)
    w.jira_session.status = 401
    call("post", "/api/stories/refresh", headers=H)
    w.qclient.s.headers["apiKey"] = "wrong"
    call("post", "/api/stories/KAN-8/commit/preview", json={"version": v}, headers=H)

    texts = list(bodies) + [("log", caplog.text)]
    for f in tmp_path.rglob("*"):
        if f.is_file() and f.suffix in (".json", ".jsonl", ".md", ".html", ".log", ".txt"):
            texts.append((str(f), f.read_text(encoding="utf-8", errors="replace")))
    for where, t in texts:
        for tok in TOKENS:
            assert tok not in t, f"{tok[:6]}… leaked in {where}"
    host_hits = [where for where, t in texts if HOST in t]
    assert host_hits == ["/api/stories/KAN-8", "/api/stories/KAN-8"], host_hits   # only the jira.url link
    assert any("QMETRY_AUTH" in t for _, t in bodies) and any("JIRA_AUTH" in t for _, t in bodies)
    clear_secrets()
