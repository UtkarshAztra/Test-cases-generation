"""UI HTTP API with fakes (TestClient; nothing real is called)."""
import json
import time

import pytest
from fastapi.testclient import TestClient

from testcase_gen.agent.trace import clear_secrets
from testcase_gen.tests.ui_fake_server import World, set_env

H = {"X-TCG-UI": "1"}


@pytest.fixture
def world(tmp_path, monkeypatch):
    set_env(monkeypatch.setenv)
    w = World(tmp_path)
    w.client = TestClient(w.app)
    yield w
    clear_secrets()


def poll(c, path, timeout=60):
    t = time.time()
    while time.time() - t < timeout:
        j = c.get(path).json()
        if j["state"] not in ("queued", "running"):
            return j
        time.sleep(0.05)
    raise AssertionError("not finished")


def generate(c, key="KAN-8", **body):
    r = c.post(f"/api/stories/{key}/generate", json={"mode": "new", **body}, headers=H)
    assert r.status_code == 202, r.text
    return poll(c, f"/api/jobs/{r.json()['job_id']}")


# ---------------------------------------------------------------- T9
def test_mutations_need_header_and_errors_have_shape(world):
    r = world.client.post("/api/stories/refresh")
    assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN"
    r = world.client.get("/api/stories/KAN-99")
    assert r.status_code == 404 and set(r.json()["error"]) >= {"code", "message", "question", "retry"}


def test_health_is_booleans_only(world):
    h = world.client.get("/api/health").json()
    assert h and all(isinstance(v, bool) for v in h.values())
    assert h["jira_configured"] and h["qmetry_configured"] and h["push_enabled"]


def test_meta(world):
    m = world.client.get("/api/meta").json()
    assert m["priorities"] == ["Critical", "High", "Medium", "Low"] and m["poll_ms"] == 1000


# ---------------------------------------------------------------- T10
def test_story_list_and_detail(world):
    d = world.client.get("/api/stories").json()
    assert [s["key"] for s in d["stories"]] == ["KAN-4", "KAN-5", "KAN-6", "KAN-7", "KAN-8"]
    assert {s["status"] for s in d["stories"]} == {"none"} and d["from_cache"] is False
    s = world.client.get("/api/stories/KAN-8").json()
    assert s["internal_key"] == "AUR-205" and s["story"]["acceptance_criteria"] and s["testcases"] is None
    assert s["jira"]["url"] == "https://canary-host.example.test/browse/KAN-8"


def test_cache_when_jira_fails(world):
    world.client.get("/api/stories")
    world.jira_session.status = 500
    d = world.client.post("/api/stories/refresh", headers=H).json()
    assert d["from_cache"] is True and d["refresh_error"]["code"] == "JIRA_UNAVAILABLE"


def test_needs_input_story(tmp_path, monkeypatch):
    set_env(monkeypatch.setenv)
    from testcase_gen.tests.ui_fake_server import kan_issues
    issues = kan_issues()
    issues["KAN-6"]["fields"]["labels"] = ["aurora"]
    w = World(tmp_path, issues=issues)
    c = TestClient(w.app)
    rows = {s["key"]: s for s in c.get("/api/stories").json()["stories"]}
    assert rows["KAN-6"]["status"] == "needs_input" and rows["KAN-5"]["status"] == "none"
    assert "label" in c.get("/api/stories/KAN-6").json()["input_stop"]["question"].lower()
    clear_secrets()


# ---------------------------------------------------------------- T11
def test_generate_then_draft_and_has_edits(world):
    j = generate(world.client)
    assert j["state"] == "done" and j["result"]["case_count"] > 0, j
    s = world.client.get("/api/stories/KAN-8").json()
    assert s["status"] == "draft" and s["testcases"]["test_cases"]
    assert all(c["commit"]["state"] == "new" for c in s["testcases"]["test_cases"])
    r = world.client.post("/api/stories/KAN-8/generate", json={"mode": "new"}, headers=H)
    assert r.status_code == 409 and r.json()["error"]["code"] == "HAS_EDITS"


def test_cancel(tmp_path, monkeypatch):
    set_env(monkeypatch.setenv)
    w = World(tmp_path, slow=0.3)
    c = TestClient(w.app)
    jid = c.post("/api/stories/KAN-8/generate", json={"mode": "new"}, headers=H).json()["job_id"]
    assert c.post(f"/api/jobs/{jid}/cancel", headers=H).status_code == 202
    assert poll(c, f"/api/jobs/{jid}")["state"] == "cancelled"
    clear_secrets()


# ---------------------------------------------------------------- T12
def test_save_round_trip_422_409_and_new_id(world):
    generate(world.client)
    tc = world.client.get("/api/stories/KAN-8").json()["testcases"]
    cases = tc["test_cases"]
    cases[0]["summary"] = "Edited by a person"
    r = world.client.put("/api/stories/KAN-8/cases", json={"base_version": tc["version"], "test_cases": cases},
                         headers=H)
    assert r.status_code == 200, r.text
    v2 = r.json()["version"]
    assert v2 != tc["version"] and list((world.cfg.out_dir / "AUR-205" / "history").glob("*.json"))
    # stale version
    r = world.client.put("/api/stories/KAN-8/cases", json={"base_version": tc["version"], "test_cases": cases},
                         headers=H)
    assert r.status_code == 409
    # empty expected result -> 422 with the path
    bad = json.loads(json.dumps(cases))
    bad[0]["steps"][0]["expected_outcome"] = ""
    r = world.client.put("/api/stories/KAN-8/cases", json={"base_version": v2, "test_cases": bad}, headers=H)
    assert r.status_code == 422
    assert {"case": cases[0]["id"], "path": "steps[0].expected_outcome"}.items() <= r.json()["error"]["fields"][0].items()
    # a new case gets the next id
    new = {"summary": "A new manual case", "priority": "Low", "covers": ["AC1"],
           "steps": [{"step_description": "Open the page", "expected_outcome": "It opens"}]}
    r = world.client.put("/api/stories/KAN-8/cases", json={"base_version": v2, "test_cases": cases + [new]}, headers=H)
    assert r.status_code == 200, r.text
    ids = [c["id"] for c in r.json()["test_cases"]]
    assert len(ids) == len(cases) + 1 and ids[-1].startswith("AUR-205-TC") and ids[-1] not in [c["id"] for c in cases]


# ---------------------------------------------------------------- T13
def _version(c, key="KAN-8"):
    return c.get(f"/api/stories/{key}").json()["testcases"]["version"]


def test_commit_gates_never_write(world):
    generate(world.client)
    v = _version(world.client)
    assert world.client.post("/api/stories/KAN-8/commit/preview", json={"version": "stale"}, headers=H).status_code == 409
    pv = world.client.post("/api/stories/KAN-8/commit/preview", json={"version": v}, headers=H).json()
    assert pv["counts"]["create"] > 0 and pv["code"]
    for body in ({"code": pv["code"]}, {"code": pv["code"], "approve": "yes"}, {"code": pv["code"], "approve": False}):
        r = world.client.post("/api/stories/KAN-8/commit", json=body, headers=H)
        assert r.status_code == 400 and r.json()["error"]["code"] == "APPROVAL_REQUIRED"
    r = world.client.post("/api/stories/KAN-8/commit", json={"code": "0000000000", "approve": True}, headers=H)
    assert r.status_code == 409 and r.json()["error"]["code"] == "PREVIEW_INVALID"
    assert world.qm.writes() == []


def test_full_commit_then_committed(world):
    generate(world.client)
    pv = world.client.post("/api/stories/KAN-8/commit/preview", json={"version": _version(world.client)},
                           headers=H).json()
    r = world.client.post("/api/stories/KAN-8/commit", json={"code": pv["code"], "approve": True}, headers=H)
    assert r.status_code == 202, r.text
    j = poll(world.client, f"/api/commits/{r.json()['commit_id']}")
    assert j["state"] == "done" and all(i["state"] == "ok" for i in j["items"])
    s = world.client.get("/api/stories/KAN-8").json()
    assert s["status"] == "committed" and all(c["commit"]["qmetry_key"] for c in s["testcases"]["test_cases"])
    pv2 = world.client.post("/api/stories/KAN-8/commit/preview", json={"version": _version(world.client)},
                            headers=H).json()
    assert pv2["counts"]["create"] == 0 and pv2["counts"]["update"] == 0


def test_push_off_is_dry_run(tmp_path, monkeypatch):
    set_env(monkeypatch.setenv)
    w = World(tmp_path, push=False)
    c = TestClient(w.app)
    generate(c)
    pv = c.post("/api/stories/KAN-8/commit/preview", json={"version": _version(c)}, headers=H).json()
    assert pv["push_enabled"] is False
    r = c.post("/api/stories/KAN-8/commit", json={"code": pv["code"], "approve": True}, headers=H)
    assert r.status_code == 200 and r.json()["dry_run"] is True and w.qm.writes() == []
    clear_secrets()


def test_files_only_known_names(world):
    generate(world.client)
    assert world.client.get("/api/stories/KAN-8/files/xlsx").status_code == 200
    assert world.client.get("/api/stories/KAN-8/files/review").status_code == 200
    for bad in ("..%2F.env", "env", "..%2F..%2Fagent.yaml"):
        assert world.client.get(f"/api/stories/KAN-8/files/{bad}").status_code == 404


# ---------------------------------------------------------------- test types summary (improvements/01)
def test_type_summary_after_generate_and_save(world):
    from collections import Counter

    from testcase_gen.agent import rules

    def counts(tc):
        return Counter(t for c in tc["test_cases"] for t in {rules.normalise_ui_type(x) for x in c["ui_test_types"]})

    generate(world.client)
    tc = world.client.get("/api/stories/KAN-8").json()["testcases"]
    ts = tc["type_summary"]
    assert ts["available"] is True and len(ts["types"]) == 13
    want = counts(tc)
    assert {t["type"]: t["count"] for t in ts["types"]} == {t: want.get(t, 0) for t in rules.FLAGGED_UI_TYPES}
    # delete one tagged case and save: its types drop by one
    gone = next(c for c in tc["test_cases"] if c["ui_test_types"])
    keep = [c for c in tc["test_cases"] if c["id"] != gone["id"]]
    r = world.client.put("/api/stories/KAN-8/cases", json={"base_version": tc["version"], "test_cases": keep,
                                                           "deleted": [gone["id"]]}, headers=H)
    assert r.status_code == 200, r.text
    after = {t["type"]: t["count"] for t in world.client.get("/api/stories/KAN-8").json()["testcases"]["type_summary"]["types"]}
    for t in {rules.normalise_ui_type(x) for x in gone["ui_test_types"]}:
        assert after[t] == want[t] - 1, t
