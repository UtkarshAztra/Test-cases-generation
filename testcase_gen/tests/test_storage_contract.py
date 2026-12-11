"""Store contract (plan 05, T5-T10): FileStore, the database-like MemoryStore and the real PgStore (local
Postgres, throw-away namespace; skipped when the database is not running) give the same answers, and
postgres-mode wiring writes no files. Live generate/import/export tests: test_storage_pg.py."""
import json
import shutil

import pytest

from testcase_gen import storage as ST
from testcase_gen.agent import knowledge as KN
from testcase_gen.agent.config import load_config
from testcase_gen.agent.human_loop import collect_questions, mark_ask_team, record_answer, parse_answer
from testcase_gen.agent.llm import LLMClient
from testcase_gen.agent.pipeline import export_results, generate
from testcase_gen.storage.files import FileStore
from testcase_gen.tests.conftest import PKG
from testcase_gen.tests.helpers import WriteBlocked, gold_file, no_writes_under
from testcase_gen.tests.memory_store import MemoryStore
from testcase_gen.tests.test_pipeline import fake_for

DROP = ("run_id", "ts", "latency_s")


@pytest.fixture
def env(tmp_path):
    kroot = tmp_path / "knowledge"
    shutil.copytree(PKG / "knowledge", kroot)
    out = tmp_path / "out"
    cfg = load_config(overrides={"llm": {"provider": "fake"}}).with_paths(knowledge=kroot, out=out)
    return cfg, kroot, out


@pytest.fixture(params=["files", "memory", "pg-live"])
def store(request, env):
    cfg, kroot, out = env
    if request.param == "pg-live":
        from testcase_gen.tests.pg_live import drop, live_store
        st = live_store()
        yield st
        drop(st)
        return
    yield ST.get_store(cfg) if request.param == "files" else MemoryStore()


# ------------------------------------------------------------------ contract, both stores

def test_get_store_files(env):
    cfg, kroot, out = env
    s = ST.get_store(cfg)
    assert isinstance(s, FileStore) and s.kind == "files" and s.out_dir == out


def test_steps_round_trip(store):
    store.save_step("r1", "AUR-201", "2-ui-map", {"a": 1, "b": ["x"]})
    store.save_step("r1", "AUR-201", "5-review-round-1", {"flags": []})
    assert store.load_step("AUR-201", "2-ui-map") == {"a": 1, "b": ["x"]}
    assert store.load_step("AUR-201", "3-plan") is None
    assert set(store.load_steps("AUR-201")) == {"2-ui-map", "5-review-round-1"}


def test_latest_step_wins(store):
    store.save_step("r1", "AUR-201", "3-plan", {"v": 1})
    store.save_step("r2", "AUR-201", "3-plan", {"v": 2})
    assert store.load_step("AUR-201", "3-plan") == {"v": 2}


def test_case_file_round_trip_and_history(store):
    doc = gold_file("AUR-201")
    assert store.load_case_file("AUR-201") is None
    v1 = store.save_case_file("AUR-201", doc, "edit")
    doc2 = json.loads(json.dumps(doc))
    doc2["test_cases"][0]["summary"] = "Changed summary"
    v2 = store.save_case_file("AUR-201", doc2, "edit")
    assert v1 != v2
    got = store.load_case_file("AUR-201")
    assert got["test_cases"][0]["summary"] == "Changed summary"
    assert [h["test_cases"][0]["summary"] for h in store.history("AUR-201")] == [doc["test_cases"][0]["summary"]]
    assert [d["story"] for d in store.case_files()] == ["AUR-201"]
    assert store.case_files(["AUR-999"]) == []


def test_trace_and_replay(store):
    sink = store.trace("20261210T000000Z-aaaaaa", "AUR-201")
    msgs = [{"role": "user", "content": "hi"}]
    sink.write({"story": "AUR-201", "step": "plan", "attempt": 1, "model": "m", "messages": msgs,
                "response": "{}", "ok": True, "input_tokens": 3, "output_tokens": 1, "latency_s": 0.5})
    sink.write({"story": "AUR-201", "step": "event", "event": "x", "data": {}})
    sink.close()
    assert sink.records == 2
    idx = store.replay_index("AUR-201")
    assert idx.size == 1
    rec = idx.take("plan", "m", msgs)
    assert rec["response"] == "{}" and rec["step"] == "plan"
    assert idx.take("plan", "m", msgs) is None           # each saved record is used once
    runs = store.trace_runs("AUR-201")
    assert len(runs) == 1 and runs[0]["lines"][0]["input_tokens"] == 3
    assert "messages" not in runs[0]["lines"][0] and "response" not in runs[0]["lines"][0]


def test_no_replay_index_without_trace(store):
    assert store.replay_index("AUR-205") is None


def test_map_and_audit(store):
    default = {"project_key": "KAN", "cases": {}, "cycles": []}
    assert store.load_map(default) == default
    store.save_map({"project_key": "KAN", "cases": {"AUR-201-TC01": {"key": "KAN-TC-1"}}, "cycles": []})
    assert store.load_map(default)["cases"]["AUR-201-TC01"]["key"] == "KAN-TC-1"
    store.audit("AUR-201", {"ts": "t", "action": "preview", "code": "abc"})


def test_ui_state(store):
    assert store.ui_state("jobs") is None
    store.save_ui_state("jobs", {"AUR-201": {"state": "done"}})
    store.save_ui_state("stories_cache", {"fetched_at": "t", "stories": []})
    assert store.ui_state("jobs") == {"AUR-201": {"state": "done"}}
    assert store.ui_state("stories_cache")["stories"] == []


def test_questions_decisions_registry(store):
    d = PKG / "knowledge" / "decisions"
    qs = json.loads((d / "questions.json").read_text(encoding="utf-8"))[:3]
    ds = json.loads((d / "decisions.json").read_text(encoding="utf-8"))[:2]
    store.save_questions(qs)
    store.save_decisions(ds)
    store.save_registry({"AUR-201": 9})
    assert store.questions() == qs
    assert store.decisions() == ds
    assert store.registry() == {"AUR-201": 9}


def test_save_with_redaction(store):
    from testcase_gen.agent.trace import clear_secrets, register_secret
    register_secret("PG_PASSWORD", "Sup3r-secret-xyz")
    try:
        store.save_step("r1", "AUR-201", "1-page-model", {"note": "pw Sup3r-secret-xyz mail a.b@corp.io"})
        body = json.dumps(store.load_step("AUR-201", "1-page-model"))
        assert "Sup3r-secret-xyz" not in body and "[REDACTED:PG_PASSWORD]" in body and "[EMAIL]" in body
    finally:
        clear_secrets()


# ------------------------------------------------------------------ the write guard

def test_guard_catches_writes(tmp_path):
    g = tmp_path / "guarded"
    g.mkdir()
    free = tmp_path / "free"
    with no_writes_under(g):
        for act in (lambda: (g / "a.txt").write_text("x"), lambda: open(g / "b.txt", "w"),
                    lambda: (g / "sub").mkdir(), lambda: shutil.copyfile(__file__, g / "c.py")):
            with pytest.raises(WriteBlocked):
                act()
        free.mkdir()
        (free / "ok.txt").write_text("fine")
        assert (g.parent / "free" / "ok.txt").read_text() == "fine"
        assert open(__file__, encoding="utf-8").read(10)      # reads are fine
    assert not any(g.iterdir())


# ------------------------------------------------------------------ postgres-mode wiring (MemoryStore)

def _strip(rec):
    return {k: v for k, v in rec.items() if k not in DROP and k != "story"}


def _pg(cfg, monkeypatch, mem):
    monkeypatch.setattr(ST, "get_store", lambda c, **k: mem)
    return cfg.with_overrides({"storage": {"backend": "postgres"}})


def test_generate_parity_and_no_files(env, monkeypatch):
    """M1/M2 with the fake LLM: the same outputs as files mode, and not one file written in postgres mode."""
    cfg, kroot, out = env
    mem = MemoryStore()
    mem.import_knowledge(kroot)                    # same start as the files run
    reg_file = (kroot / "decisions" / "id_registry.json").read_bytes()
    rf = generate("AUR-205", cfg, client=LLMClient(cfg, fake_for()))
    file_lines = [json.loads(x) for x in next((out / "AUR-205" / "trace").glob("*.jsonl")).read_text(
        encoding="utf-8").splitlines()]
    file_steps = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (out / "AUR-205" / "steps").glob("*.json")}
    reg_after_files = json.loads((kroot / "decisions" / "id_registry.json").read_text(encoding="utf-8"))

    shutil.rmtree(out)
    (kroot / "decisions" / "id_registry.json").write_bytes(reg_file)
    pcfg = _pg(cfg, monkeypatch, mem)
    snapshot = sorted(p.relative_to(kroot).as_posix() + str(p.stat().st_mtime_ns)
                      for p in (kroot / "decisions").iterdir())
    with no_writes_under(out, kroot / "decisions"):
        client = LLMClient(pcfg, fake_for())
        rp = generate("AUR-205", pcfg, client=client)
        assert export_results([rp], pcfg) == []
        collect_questions([rp], path=kroot / "decisions" / "questions.json", store=mem)
    assert not out.exists()
    assert snapshot == sorted(p.relative_to(kroot).as_posix() + str(p.stat().st_mtime_ns)
                              for p in (kroot / "decisions").iterdir())

    assert [c for c in rp.cases] == [c for c in rf.cases]
    assert (rp.review_rounds, rp.open_flags, rp.issues) == (rf.review_rounds, rf.open_flags, rf.issues)
    assert [_strip(r) for r in mem.trace_rows] == [_strip(r) for r in file_lines]
    assert {n: mem.load_step("AUR-205", n) for n in file_steps} == file_steps
    assert mem.reg == reg_after_files
    assert rp.knowledge_hash == rf.knowledge_hash          # same decisions bytes -> same hash
    run = mem.runs[rp.run_id]
    assert run["status"] == "done" and run["kind"] == "generate" and run["totals"]["input_tokens"] > 0
    doc = mem.load_case_file("AUR-205")
    assert doc["test_cases"] and len(mem.versions["AUR-205"]) == 1 and mem.versions["AUR-205"][0]["source"] == "agent"
    assert any(q["story"] == "AUR-205" for q in mem.qs)


def test_second_generate_keeps_versions(env, monkeypatch):
    cfg, kroot, out = env
    mem = MemoryStore()
    mem.import_knowledge(kroot)
    pcfg = _pg(cfg, monkeypatch, mem)
    with no_writes_under(out, kroot / "decisions"):
        for _ in range(2):
            r = generate("AUR-205", pcfg, client=LLMClient(pcfg, fake_for()))
            export_results([r], pcfg)
    assert len(mem.versions["AUR-205"]) == 2 and r.changes is not None
    assert len({row["run_id"] for row in mem.trace_rows}) == 2


def test_resume_from_rows_matches_files(env, monkeypatch, tmp_path):
    """M5: a resumed postgres-mode run replays the saved calls exactly like a resumed files-mode run."""
    cfg, kroot, out = env
    mem = MemoryStore()
    mem.import_knowledge(kroot)                    # same start as the files runs
    generate("AUR-205", cfg, client=LLMClient(cfg, fake_for()))
    cf = LLMClient(cfg, fake_for())
    rf = generate("AUR-205", cfg, client=cf, resume=True)

    pcfg = _pg(cfg, monkeypatch, mem)
    generate("AUR-205", pcfg, client=LLMClient(pcfg, fake_for()))
    cp = LLMClient(pcfg, fake_for())
    rp = generate("AUR-205", pcfg, client=cp, resume=True)
    replayed_p = sum(1 for r in mem.trace_rows if r.get("replayed"))
    replayed_f = sum(1 for p in (out / "AUR-205" / "trace").glob("*.jsonl")
                     for x in p.read_text(encoding="utf-8").splitlines() if json.loads(x).get("replayed"))
    assert replayed_p == replayed_f > 0
    assert rp.cases == rf.cases


def test_database_down_stops_before_any_llm_call(env, monkeypatch):
    cfg, kroot, out = env
    mem = MemoryStore()
    mem.down = True
    pcfg = _pg(cfg, monkeypatch, mem)
    fake = fake_for()
    with no_writes_under(out, kroot / "decisions"), pytest.raises(ST.StorageDown):
        generate("AUR-205", pcfg, client=LLMClient(pcfg, fake))
    assert mem.trace_rows == [] and mem.runs == {}


def test_failed_run_is_marked(env, monkeypatch):
    from testcase_gen.agent.llm import FakeAdapter
    cfg, kroot, out = env
    mem = MemoryStore()
    mem.import_knowledge(kroot)
    pcfg = _pg(cfg, monkeypatch, mem)
    with pytest.raises(Exception):
        generate("AUR-205", pcfg, client=LLMClient(pcfg, FakeAdapter()))   # nothing queued: the first call fails
    assert [r["status"] for r in mem.runs.values()] == ["failed"]


def test_unreachable_postgres_stops_clearly(env, monkeypatch):
    """The real PgStore against a closed local port: a plain 'not running' message before any LLM call."""
    cfg, kroot, out = env
    monkeypatch.setenv("TCGEN_PG_USER", "u")
    monkeypatch.setenv("TCGEN_PG_DB", "d")
    monkeypatch.setenv("TCGEN_PG_PASSWORD", "not-a-real-password")
    monkeypatch.setenv("TCGEN_PG_PORT", "1")
    pcfg = cfg.with_overrides({"storage": {"backend": "postgres", "postgres": {"connect_timeout_s": 2}}})
    fake = fake_for()
    with no_writes_under(out, kroot / "decisions"), pytest.raises(ST.StorageDown) as e:
        generate("AUR-205", pcfg, client=LLMClient(pcfg, fake))
    assert "testcase-gen db up" in e.value.message and "not-a-real-password" not in e.value.message


def test_human_loop_on_store(env):
    cfg, kroot, out = env
    from testcase_gen.tests.test_human_loop import ANSWER, result_201
    mem = MemoryStore()
    mem.import_knowledge(kroot)
    before = (kroot / "decisions" / "questions.json").read_bytes()
    with no_writes_under(kroot / "decisions"):
        qs = collect_questions([result_201()], path=kroot / "decisions" / "questions.json", store=mem)
        new = [q for q in qs if q["story"] == "AUR-201" and q["status"] == "open"][-1]["id"]
        mark_ask_team([new], True, kn_root=kroot, store=mem)
        dec = record_answer(new, parse_answer(ANSWER), kn_root=kroot, store=mem)
    assert (kroot / "decisions" / "questions.json").read_bytes() == before
    assert any(d["id"] == dec["id"] for d in mem.ds)
    assert next(q for q in mem.qs if q["id"] == new)["status"] == "answered"
    assert KN.Knowledge(kroot, store=mem).questions() == mem.qs
    # decisions bytes saved by the store hash like the same files on disk
    nb = mem.decisions_files()
    for rel, body in nb.items():
        (kroot / rel).write_bytes(body)
    assert KN.knowledge_hash(kroot) == KN.knowledge_hash(kroot, decisions_files=nb)


def test_qmetry_reads_and_writes_through_store(env, monkeypatch):
    from testcase_gen.agent import qmetry as Q
    from testcase_gen.ui import push as P
    cfg, kroot, out = env
    mem = MemoryStore()
    mem.save_case_file("AUR-201", gold_file("AUR-201"), "agent")
    pcfg = _pg(cfg, monkeypatch, mem)
    with no_writes_under(out):
        assert [c["_story"] for c in Q.load_cases(out, store=mem)][:1] == ["AUR-201"]
        assert Q.load_map(pcfg)["cases"] == {}
        Q.save_map(pcfg, {"project_key": "KAN", "cases": {"x": {}}, "cycles": []})
        P.audit(pcfg, "AUR-201", action="preview", code="c1", counts={"create": 1}, bogus="dropped")
    assert Q.load_map(pcfg)["cases"] == {"x": {}}
    assert mem.commit_log[0]["action"] == "preview" and "bogus" not in mem.commit_log[0]
