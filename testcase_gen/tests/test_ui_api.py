"""UI HTTP API with fakes (TestClient; nothing real is called)."""
import json
import time

import pytest
from fastapi.testclient import TestClient

from testcase_gen.agent.trace import clear_secrets
from testcase_gen.tests.ui_fake_server import World, set_env

H = {"X-TCG-UI": "1"}


@pytest.fixture(params=["files", "postgres", "pg-live"])
def world(request, tmp_path, monkeypatch):
    """Every API test runs on files, on the database-like MemoryStore, and on the real local Postgres
    (PgStore in a throw-away namespace; skipped when `testcase-gen db up` has not been run)."""
    live = None
    if request.param == "pg-live":
        from testcase_gen.tests.pg_live import live_store
        live = live_store()
    set_env(monkeypatch.setenv)
    store = None
    if request.param in ("postgres", "pg-live"):
        import shutil
        from testcase_gen.tests.conftest import PKG
        from testcase_gen.tests.memory_store import MemoryStore
        from testcase_gen.tests.ui_fake_server import use_store
        store = live or MemoryStore()
        shutil.copytree(PKG / "knowledge", tmp_path / "knowledge")
        use_store(monkeypatch, store, tmp_path / "knowledge")
    w = World(tmp_path, store=store)
    w.pg = store is not None
    w.client = TestClient(w.app)
    yield w
    clear_secrets()
    if live is not None:
        from testcase_gen.tests.pg_live import drop
        drop(live)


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
    assert v2 != tc["version"] and _history(world, "AUR-205")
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


def test_postgres_mode_writes_no_files(world):
    """Spec 05 A4/A7 with fakes: list, generate, edit, downloads, preview and commit in postgres mode leave
    out/ and knowledge/decisions/ untouched; everything lands in the store."""
    if not world.pg:
        pytest.skip("postgres mode only")
    from testcase_gen.tests.helpers import no_writes_under
    out, dec = world.cfg.out_dir, world.cfg.knowledge_dir / "decisions"
    before = sorted((p.name, p.stat().st_mtime_ns) for p in dec.iterdir())
    with no_writes_under(out, dec):
        generate(world.client)
        tc = world.client.get("/api/stories/KAN-8").json()["testcases"]
        cases = tc["test_cases"]
        cases[0]["summary"] = "Edited on Postgres"
        assert world.client.put("/api/stories/KAN-8/cases", json={"base_version": tc["version"], "test_cases": cases},
                                headers=H).status_code == 200
        for name in ("json", "review", "xlsx"):
            r = world.client.get(f"/api/stories/KAN-8/files/{name}")
            assert r.status_code == 200 and len(r.content) > 100, name
        pv = world.client.post("/api/stories/KAN-8/commit/preview", json={"version": _version(world.client)},
                               headers=H).json()
        r = world.client.post("/api/stories/KAN-8/commit", json={"code": pv["code"], "approve": True}, headers=H)
        assert poll(world.client, f"/api/commits/{r.json()['commit_id']}")["state"] == "done"
        assert world.client.get("/api/dashboard").status_code == 200
    assert not out.exists()
    assert before == sorted((p.name, p.stat().st_mtime_ns) for p in dec.iterdir())
    s = world.store
    if hasattr(s, "trace_rows"):                   # MemoryStore
        sources, statuses, traced = [v["source"] for v in s.versions["AUR-205"]], \
            [r["status"] for r in s.runs.values()], bool(s.trace_rows)
        qmap, log = s.map, s.commit_log
    else:                                          # PgStore: the same facts through its queries
        sources, statuses = [v["source"] for v in s.versions("AUR-205")], [r["status"] for r in s.runs("AUR-205")]
        traced, qmap, log = bool(s.trace_lines("AUR-205")), s.load_map({}), s.commit_log()
        assert s.out_file("AUR-205/AUR-205-review.md")    # the report written at generate time
    assert sources == ["agent", "edit"]
    assert statuses in (["done"], ["issues"])
    assert traced and s.load_step("AUR-205", "4-cases-written")
    assert len(qmap["cases"]) == len(cases)
    acts = [c["action"] for c in log]
    assert acts[-2:] == ["approved", "push"] and log[-1]["result"] == "done" and "preview" in acts
    assert s.ui_state("jobs")["AUR-205"]["state"] == "done" and s.ui_state("stories_cache")["stories"]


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


# ---------------------------------------------------------------- test types summary (spec Phase1/improvements/Phase1/01.test-types-summary)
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


# ---------------------------------------------------------------- review details (spec Phase1/improvements/review-details/02)
def _rs(c, key="KAN-8"):
    return c.get(f"/api/stories/{key}").json()["testcases"]


def test_review_summary_after_generate(world):
    import time
    generate(world.client)
    t0 = time.perf_counter()
    tc = _rs(world.client)
    took = time.perf_counter() - t0
    rs = tc["review_summary"]
    assert "error" not in rs
    assert rs["totals"]["cases"] == len(tc["test_cases"])
    assert rs["coverage"]["total"] == len(tc["acceptance_criteria"])
    assert rs["totals"]["edited_since_review"] == 0
    assert set(rs["cases"]) == {c["id"] for c in tc["test_cases"]}
    assert len(rs["open"]) == len(tc["open_flags"])
    assert took < 2.0  # whole GET; the summary itself is a small part


def test_review_summary_after_save_marks_edited(world):
    generate(world.client)
    tc = _rs(world.client)
    cases = tc["test_cases"]
    target = cases[0]["id"]
    cases[0]["steps"][0]["step_description"] = cases[0]["steps"][0]["step_description"] + " Then wait."
    r = world.client.put("/api/stories/KAN-8/cases", json={"base_version": tc["version"], "test_cases": cases},
                         headers=H)
    assert r.status_code == 200, r.text
    rs = _rs(world.client)["review_summary"]
    assert rs["cases"][target]["edited"] is True
    assert all(x["state"] != "fail" or x["by"] != "reviewer" for x in rs["cases"][target]["rules"])
    assert rs["totals"]["edited_since_review"] == 1
    assert rs["banner"] is None
    assert len(_history(world, "AUR-205")) == 1


def test_review_summary_coverage_updates_on_save(world):
    generate(world.client)
    tc = _rs(world.client)
    ac = next(a["id"] for a in tc["review_summary"]["coverage"]["acs"] if a["state"] == "covered")
    cases = tc["test_cases"]
    for c in cases:
        if ac in c["covers"] and len(c["covers"]) > 1:
            c["covers"].remove(ac)
    if any(ac in c["covers"] for c in cases):  # cases that only cover this AC: move them to another AC
        other = next(a for a in tc["acceptance_criteria"] if a != ac)
        for c in cases:
            if ac in c["covers"]:
                c["covers"] = [other]
    r = world.client.put("/api/stories/KAN-8/cases", json={"base_version": tc["version"], "test_cases": cases},
                         headers=H)
    assert r.status_code == 200, r.text
    tc2 = _rs(world.client)
    acs = {a["id"]: a for a in tc2["review_summary"]["coverage"]["acs"]}
    assert acs[ac]["state"] == "gap" and acs[ac]["cases"] == []
    cases = tc2["test_cases"]
    cases[0]["covers"] = cases[0]["covers"] + [ac]
    r = world.client.put("/api/stories/KAN-8/cases", json={"base_version": tc2["version"], "test_cases": cases},
                         headers=H)
    assert r.status_code == 200, r.text
    acs = {a["id"]: a for a in _rs(world.client)["review_summary"]["coverage"]["acs"]}
    assert acs[ac]["state"] == "covered" and acs[ac]["cases"] == [cases[0]["id"]]


def test_review_summary_no_llm_on_get(world, monkeypatch):
    from testcase_gen.agent import llm
    generate(world.client)

    def boom(*a, **k):
        raise AssertionError("LLM called while reading the story")
    for name in ("complete_json", "complete"):
        for cls in (getattr(llm, "LLMClient", None), llm.FakeAdapter, llm.DatabricksAdapter):
            if cls is not None and hasattr(cls, name):
                monkeypatch.setattr(cls, name, boom)
    monkeypatch.setattr(llm, "render", boom)
    r = world.client.get("/api/stories/KAN-8")
    assert r.status_code == 200 and "error" not in r.json()["testcases"]["review_summary"]


# ---------------------------------------------------------------- dashboard (spec Phase1/improvements/dashboard/03)
def _dash(c):
    r = c.get("/api/dashboard")
    assert r.status_code == 200, r.text
    return r.json()


def test_dashboard_matches_story_view(world):
    generate(world.client)
    t0 = time.perf_counter()
    j = _dash(world.client)
    took = time.perf_counter() - t0
    assert took < 0.5
    assert j["from_cache"] is True and j["note"] is None
    assert [r["key"] for r in j["stories"]] == [s["key"] for s in world.client.get("/api/stories").json()["stories"]]
    for row in j["stories"]:
        d = world.client.get(f"/api/stories/{row['key']}").json()
        assert row["open_questions"] == len(d["questions"]) and row["status"] == d["status"]
        tc = d["testcases"]
        if not tc:
            assert row["cases"] is None
            continue
        rs, ts = tc["review_summary"], tc["type_summary"]
        assert row["cases"] == len(tc["test_cases"])
        assert row["types_applied"] == ts["applied"] and row["type_gaps"] == ts["gaps"]
        assert (row["acs_covered"], row["acs_total"]) == (rs["coverage"]["covered"], rs["coverage"]["total"])
        assert (row["pass_all"], row["with_issues"]) == (rs["totals"]["pass_all"], rs["totals"]["with_issues"])
        assert row["open_flags"] == len(rs["open"])
    o = j["overall"]
    rows = j["stories"]
    assert o["cases"]["total"] == sum(r["cases"] or 0 for r in rows)
    assert o["open"]["questions"] == sum(r["open_questions"] for r in rows)
    assert o["open"]["review_flags"] == sum(r["open_flags"] or 0 for r in rows)
    assert sum(p["count"] for p in o["cases"]["by_priority"]) == o["cases"]["total"]
    s = o["stories"]
    assert s["committed"] + s["draft"] + s["not_started"] == s["total"] == 5


def test_dashboard_runs_after_generate(world):
    generate(world.client)
    runs = [r for r in _dash(world.client)["runs"] if r["story_key"] == "KAN-8"]
    assert len(runs) == 1
    r = runs[0]
    n = len(world.client.get("/api/stories/KAN-8").json()["testcases"]["test_cases"])
    assert r["result"] == "Current file" and r["llm_calls"] >= 1 and r["duration_s"] is not None
    assert r["planned"] is not None and r["written"] is not None and r["after_review"] == n
    row = next(x for x in _dash(world.client)["stories"] if x["key"] == "KAN-8")
    assert row["last_run"] == r["started_at"]


def test_dashboard_after_save_adds_case(world):
    generate(world.client)
    before = _dash(world.client)
    tc = world.client.get("/api/stories/KAN-8").json()["testcases"]
    new = {"summary": "A new manual case", "priority": "Low", "covers": ["AC1"],
           "steps": [{"step_description": "Open the page", "expected_outcome": "The page title is shown"}]}
    r = world.client.put("/api/stories/KAN-8/cases",
                         json={"base_version": tc["version"], "test_cases": tc["test_cases"] + [new]}, headers=H)
    assert r.status_code == 200, r.text
    after = _dash(world.client)
    assert after["overall"]["cases"]["total"] == before["overall"]["cases"]["total"] + 1
    run = lambda d: next(x for x in d["runs"] if x["story_key"] == "KAN-8")  # noqa: E731
    assert run(after)["after_review"] == run(before)["after_review"]


def test_dashboard_calls_nothing_external(world, monkeypatch):
    from testcase_gen.agent import llm
    generate(world.client)

    def boom(*a, **k):
        raise AssertionError("external call while reading the dashboard")
    for name in ("complete_json", "complete"):
        for cls in (getattr(llm, "LLMClient", None), llm.FakeAdapter, llm.DatabricksAdapter):
            if cls is not None and hasattr(cls, name):
                monkeypatch.setattr(cls, name, boom)
    jira_calls = len(getattr(world.jira_session, "calls", []) or [])
    monkeypatch.setattr(world.jira_session, "get", boom, raising=False)
    monkeypatch.setattr(world.jira_session, "post", boom, raising=False)
    monkeypatch.setattr(world.qm, "request", boom, raising=False)
    j = _dash(world.client)
    assert j["overall"]["stories"]["total"] == 5
    assert len(getattr(world.jira_session, "calls", []) or []) == jira_calls


def test_dashboard_no_trace_or_question_text(world):
    from testcase_gen.agent.knowledge import Knowledge
    generate(world.client)
    j = _dash(world.client)
    blob = json.dumps(j)
    for k in ('"messages"', '"response"', '"errors"', '"text"'):
        assert k not in blob
    for q in Knowledge(world.cfg.knowledge_dir, store=world.store).questions():
        if q.get("text") and len(q["text"]) > 20:
            assert q["text"] not in blob
    for run in j["runs"]:
        assert set(run) <= {"story_key", "run_id", "started_at", "duration_s", "llm_calls", "failed_attempts",
                            "replayed", "input_tokens", "output_tokens", "reviewer_ok", "review_rounds", "planned",
                            "written", "after_review", "result"}


def test_dashboard_without_story_cache(world):
    generate(world.client)
    if world.pg:
        world.store.delete_ui_state("stories_cache")
    else:
        (world.cfg.out_dir / "_ui" / "stories.json").unlink()
    j = _dash(world.client)
    assert j["from_cache"] is False and j["note"]
    assert [r["key"] for r in j["stories"]] == ["KAN-8"]
    if world.pg:
        assert world.store.ui_state("stories_cache") is None  # Jira was not asked for the list
    else:
        assert not (world.cfg.out_dir / "_ui" / "stories.json").exists()  # Jira was not asked for the list


def test_dashboard_story_error_isolated(world):
    generate(world.client)
    if world.pg:
        real = world.store.load_case_file

        def broken(story):
            if story == "AUR-205":
                raise ValueError("unreadable row")
            return real(story)
        world.store.load_case_file = broken
    else:
        (world.cfg.out_dir / "AUR-205" / "AUR-205-testcases.json").write_text("{not json", encoding="utf-8")
    j = _dash(world.client)
    rows = {r["key"]: r for r in j["stories"]}
    assert rows["KAN-8"]["error"] and rows["KAN-4"]["error"] is None
    assert j["overall"]["stories"]["total"] == 5


# ---------------------------------------------------------------- open questions chat (spec Phase1/improvements/open-questions-chat/04)
def _qview(c, sel="KAN-5"):
    c.get("/api/stories")  # the UI always loads the (cached) list first
    r = c.get(f"/api/questions?selected={sel}")
    assert r.status_code == 200, r.text
    return r.json()


def _kn(w, name):
    if w.pg:
        return {"questions.json": w.store.questions, "decisions.json": w.store.decisions}[name]()
    return json.loads((w.cfg.knowledge_dir / "decisions" / name).read_text(encoding="utf-8"))


def _history(w, key):
    """Earlier versions of the story's case file (files: history/ copies; postgres: older version rows)."""
    if w.pg:
        return w.store.history(key)
    return list((w.cfg.out_dir / key / "history").glob("*-testcases.json"))


def _real_mtime():
    from testcase_gen.tests.conftest import PKG
    return (PKG / "knowledge" / "decisions" / "decisions.json").stat().st_mtime_ns


def test_questions_counts(world):
    v = _qview(world.client)
    k5 = v["stories"][0]
    assert k5["key"] == "KAN-5" and v["counts"]["story"] == len(k5["entries"]) > 0
    assert v["counts"]["total"] == sum(len(b["entries"]) for b in v["stories"])
    for b in v["stories"]:
        texts = [" ".join(e["text"].lower().split()) for e in b["entries"]]
        assert len(texts) == len(set(texts)), b["key"]


def test_answer_stored_question(world):
    before_real = _real_mtime()
    v = _qview(world.client)
    e = next(x for x in v["stories"][0]["entries"] if x["stored"])
    n_dec = len(_kn(world, "decisions.json"))
    r = world.client.post("/api/questions/answer", json={"id": e["id"], "answer": "Yes, intended.", "selected": "KAN-5"},
                          headers=H)
    assert r.status_code == 200, r.text
    out = r.json()
    decs = _kn(world, "decisions.json")
    assert len(decs) == n_dec + 1 and decs[-1]["id"] == out["decision"]["id"]
    assert decs[-1]["question"] == e["ids"][0] and "Answer: Yes, intended." in decs[-1]["decided"]
    assert "AUR-202" in decs[-1]["stories"] and out["decision"]["stories"] == ["KAN-5"]
    qs = {q["id"]: q for q in _kn(world, "questions.json")}
    assert all(qs[i]["status"] == "answered" and qs[i]["decision"] == decs[-1]["id"] for i in e["ids"])
    assert out["counts"] == {"story": v["counts"]["story"] - 1, "total": v["counts"]["total"] - 1}
    assert _real_mtime() == before_real
    # second answer is refused
    r = world.client.post("/api/questions/answer", json={"id": e["ids"][0], "answer": "Again"}, headers=H)
    assert r.status_code in (404, 409)


def test_answer_not_stored_oq(world):
    v = _qview(world.client)
    e = next((x for x in v["stories"][0]["entries"] if not x["stored"]), None)
    if e is None:
        pytest.skip("every KAN-5 story question is already stored")
    r = world.client.post("/api/questions/answer", json={"id": e["id"], "answer": "Warn the user first."}, headers=H)
    assert r.status_code == 200, r.text
    q = next(q for q in _kn(world, "questions.json") if q.get("source_ref") == e["source_ref"])
    assert q["status"] == "answered" and q["source"] == "story_oq"
    assert _kn(world, "decisions.json")[-1]["question"] == q["id"]


def test_answer_errors(world):
    v = _qview(world.client)
    e = v["stories"][0]["entries"][0]
    assert world.client.post("/api/questions/answer", json={"id": e["id"], "answer": "  "}, headers=H).status_code == 400
    assert world.client.post("/api/questions/answer", json={"id": e["id"], "answer": "x" * 1001}, headers=H).status_code == 400
    assert world.client.post("/api/questions/answer", json={"id": "Q99999", "answer": "x"}, headers=H).status_code == 404
    assert world.client.post("/api/questions/answer", json={"id": e["id"], "answer": "x"}).status_code == 403


def test_ask_team_and_team_text(world):
    # start from no marks: the test copy of the real knowledge may carry marks made in the UI
    import json
    qp = world.cfg.knowledge_dir / "decisions" / "questions.json"
    qs = world.store.questions() if world.pg else json.loads(qp.read_text(encoding="utf-8"))
    for q in qs:
        q.pop("ask_team", None)
    if world.pg:
        world.store.save_questions(qs)
    else:
        qp.write_text(json.dumps(qs, indent=2, ensure_ascii=False), encoding="utf-8")
    v = _qview(world.client)
    e = v["stories"][0]["entries"][1]
    assert world.client.get("/api/questions/team-text").json()["n"] == 0
    r = world.client.post("/api/questions/ask-team", json={"id": e["id"], "on": True}, headers=H)
    assert r.status_code == 200, r.text
    t = world.client.get("/api/questions/team-text").json()
    assert t["n"] == 1 and t["text"].startswith("Questions for the team") and "KAN-5" in t["text"]
    assert e["text"][:40] in t["text"]
    assert r.json()["counts"]["total"] == v["counts"]["total"]  # still open
    v2 = _qview(world.client)
    assert next(x for x in v2["stories"][0]["entries"] if x["text"] == e["text"])["ask_team"] is True
    entry_id = next(x for x in v2["stories"][0]["entries"] if x["text"] == e["text"])["id"]
    world.client.post("/api/questions/ask-team", json={"id": entry_id, "on": False}, headers=H)
    assert world.client.get("/api/questions/team-text").json()["n"] == 0


def test_questions_routes_no_outbound(world, monkeypatch):
    from testcase_gen.agent import llm

    def boom(*a, **k):
        raise AssertionError("LLM used by the questions chat")
    monkeypatch.setattr(llm.LLMClient, "__init__", boom)
    monkeypatch.setattr(llm, "render", boom)
    v = _qview(world.client)
    jira_before, qm_before = len(world.jira_session.calls), len(world.qm.log)
    e = v["stories"][0]["entries"][0]
    world.client.get("/api/questions?selected=KAN-5")
    world.client.post("/api/questions/ask-team", json={"id": e["id"], "on": True}, headers=H)
    world.client.get("/api/questions/team-text")
    assert world.client.post("/api/questions/answer", json={"id": v["stories"][0]["entries"][-1]["id"], "answer": "ok"},
                             headers=H).status_code == 200
    assert len(world.jira_session.calls) == jira_before and len(world.qm.log) == qm_before
    assert world.qm.writes() == []
