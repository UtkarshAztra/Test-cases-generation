"""The real local Postgres (plan 05 T8-T16): generate, resume, import and export through PgStore with the fake
LLM, each test in its own throw-away namespace. Skipped when the database is not running (`testcase-gen db up`).
Nothing under the real out/ or knowledge/ is written: the inputs are copies under tmp_path."""
import json
import shutil
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from testcase_gen import storage as ST
from testcase_gen.agent import knowledge as KN
from testcase_gen.agent.config import REPO_ROOT, load_config
from testcase_gen.agent.llm import LLMClient
from testcase_gen.agent.pipeline import export_results, generate
from testcase_gen.storage import dbtools
from testcase_gen.tests.conftest import PKG
from testcase_gen.tests.helpers import no_writes_under
from testcase_gen.tests.pg_live import drop, live_store
from testcase_gen.tests.test_pipeline import fake_for

DROP = ("run_id", "ts", "latency_s", "story")


@pytest.fixture
def env(tmp_path):
    """Files-mode cfg and the matching postgres-mode cfg on a fresh namespace of the live database."""
    ns = f"test_{uuid.uuid4().hex[:10]}"
    st = live_store(ns)                            # skips when the database is not running
    kroot = tmp_path / "knowledge"
    shutil.copytree(PKG / "knowledge", kroot)
    out = tmp_path / "out"
    cfg = load_config(overrides={"llm": {"provider": "fake"}}).with_paths(knowledge=kroot, out=out)
    pcfg = cfg.with_overrides({"storage": {"backend": "postgres", "namespace": ns}})
    store = ST.get_store(pcfg)
    assert store.ns == ns and store.kind == "postgres"
    store.import_knowledge(kroot)
    yield SimpleNamespace(cfg=cfg, pcfg=pcfg, kroot=kroot, out=out, store=store)
    drop(st)
    store.close()


def _strip(rec):
    return {k: v for k, v in rec.items() if k not in DROP}


def test_generate_parity_with_files_and_no_files(env):
    reg_file = (env.kroot / "decisions" / "id_registry.json").read_bytes()
    rf = generate("AUR-205", env.cfg, client=LLMClient(env.cfg, fake_for()))
    file_lines = [json.loads(x) for x in next((env.out / "AUR-205" / "trace").glob("*.jsonl")).read_text(
        encoding="utf-8").splitlines()]
    file_steps = {p.stem: json.loads(p.read_text(encoding="utf-8"))
                  for p in (env.out / "AUR-205" / "steps").glob("*.json")}
    reg_after = json.loads((env.kroot / "decisions" / "id_registry.json").read_text(encoding="utf-8"))
    shutil.rmtree(env.out)
    (env.kroot / "decisions" / "id_registry.json").write_bytes(reg_file)

    with no_writes_under(env.out, env.kroot / "decisions"):
        rp = generate("AUR-205", env.pcfg, client=LLMClient(env.pcfg, fake_for()))
        assert export_results([rp], env.pcfg) == []
    assert not env.out.exists()
    s = env.store
    assert rp.cases == rf.cases and (rp.review_rounds, rp.open_flags) == (rf.review_rounds, rf.open_flags)
    rows = [json.loads(line) for _r, _s, line in s.trace_lines("AUR-205")]
    assert [_strip(r) for r in rows] == [_strip(r) for r in file_lines]
    assert {n: s.load_step("AUR-205", n) for n in file_steps} == file_steps
    assert s.registry() == reg_after
    assert rp.knowledge_hash == rf.knowledge_hash
    run = s.runs("AUR-205")[0]
    assert run["status"] == "done" and run["kind"] == "generate" and run["input_tokens"] > 0
    assert run["llm_calls"] == sum(1 for r in file_lines if r.get("step") != "event")
    assert [v["source"] for v in s.versions("AUR-205")] == ["agent"]
    assert s.out_file("AUR-205/AUR-205-review.md")


def test_second_generate_keeps_both_versions(env):
    with no_writes_under(env.out, env.kroot / "decisions"):
        for _ in range(2):
            r = generate("AUR-205", env.pcfg, client=LLMClient(env.pcfg, fake_for()))
            export_results([r], env.pcfg)
    s = env.store
    assert [v["version_no"] for v in s.versions("AUR-205")] == [1, 2]
    assert len(s.runs("AUR-205")) == 2 and len(s.history("AUR-205")) == 1


def test_resume_replays_from_rows_like_files(env):
    generate("AUR-205", env.cfg, client=LLMClient(env.cfg, fake_for()))
    rf = generate("AUR-205", env.cfg, client=LLMClient(env.cfg, fake_for()), resume=True)
    replayed_f = sum(1 for p in (env.out / "AUR-205" / "trace").glob("*.jsonl")
                     for x in p.read_text(encoding="utf-8").splitlines() if json.loads(x).get("replayed"))
    generate("AUR-205", env.pcfg, client=LLMClient(env.pcfg, fake_for()))
    rp = generate("AUR-205", env.pcfg, client=LLMClient(env.pcfg, fake_for()), resume=True)
    replayed_p = sum(1 for _r, _s, line in env.store.trace_lines("AUR-205") if json.loads(line).get("replayed"))
    assert replayed_p == replayed_f > 0 and rp.cases == rf.cases


def test_failed_run_is_marked(env):
    from testcase_gen.agent.llm import FakeAdapter
    with pytest.raises(Exception):
        generate("AUR-205", env.pcfg, client=LLMClient(env.pcfg, FakeAdapter()))
    assert [r["status"] for r in env.store.runs("AUR-205")] == ["failed"]


def test_knowledge_hash_equal_from_database(env):
    assert KN.knowledge_hash(env.kroot, decisions_files=env.store.decisions_files()) == KN.knowledge_hash(env.kroot)


def test_import_then_export_gives_the_same_bytes(env, tmp_path):
    """A copy of the real out/ and knowledge/ goes in and comes back out byte for byte (xlsx: same cells)."""
    real_out = Path(load_config().out_dir)
    if not any(real_out.glob("*/*-testcases.json")):
        pytest.skip("no real out/ data to round-trip")
    src_out = tmp_path / "src-out"
    shutil.copytree(real_out, src_out, ignore=shutil.ignore_patterns("e2e"))
    cfg = env.pcfg.with_paths(out=src_out, knowledge=env.kroot)
    lines = []
    with no_writes_under(src_out, env.kroot):
        assert dbtools.do_import(env.store, cfg, out=lines.append, replace=True) == 0
        dest = tmp_path / "export"
        assert dbtools.do_export(env.store, cfg, out=lines.append, to=str(dest)) == 0
    pairs = [(p, src_out / p.relative_to(dest / "out")) for p in (dest / "out").rglob("*") if p.is_file()]
    pairs += [(p, env.kroot / p.relative_to(dest / "knowledge")) for p in (dest / "knowledge").rglob("*") if p.is_file()]
    diff = [str(b) for a, b in pairs if b.suffix != ".xlsx" and a.read_bytes() != b.read_bytes()]
    assert diff == [] and len(pairs) > 20
    import openpyxl
    for a, b in pairs:
        if b.suffix == ".xlsx":
            cells = [[[c.value for c in r] for r in ws.iter_rows()] for ws in openpyxl.load_workbook(a).worksheets]
            assert cells == [[[c.value for c in r] for r in ws.iter_rows()]
                             for ws in openpyxl.load_workbook(b).worksheets], b
    assert dbtools.do_import(env.store, cfg, out=lines.append) == 2      # refuses to import twice
    assert "--replace" in lines[-1]


def test_export_refuses_real_folders(env):
    lines = []
    assert dbtools.do_export(env.store, env.pcfg, out=lines.append, to=str(REPO_ROOT / "out")) == 2
    assert "overlaps" in lines[-1]


def test_check_scans_for_secrets_without_printing_them(env):
    from testcase_gen.agent.trace import clear_secrets, register_secret
    s = env.store
    s.save_ui_state("jobs", {"note": "plain Zq9-unmasked-value"})      # stored before the value is registered
    register_secret("FAKE_TOKEN", "Zq9-unmasked-value")
    lines = []
    try:
        assert dbtools.do_check(s, out=lines.append) == 1
    finally:
        clear_secrets()
    text = "\n".join(lines)
    assert "FAIL: secret FAKE_TOKEN found in plain text in ui_state.doc" in text
    assert "Zq9-unmasked-value" not in text and s.settings.password not in text


def test_migrate_is_idempotent(env):
    lines = []
    assert dbtools.do_migrate(env.pcfg, out=lines.append) == 0
    assert "nothing to apply" in lines[-1]
