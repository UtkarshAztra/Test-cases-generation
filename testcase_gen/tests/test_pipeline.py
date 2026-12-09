import json
import shutil

import pytest
from openpyxl import load_workbook

from testcase_gen.agent.config import load_config
from testcase_gen.agent.llm import FakeAdapter, LLMClient
from testcase_gen.agent.pipeline import export_results, generate
from testcase_gen.agent.read_story import InputStop
from testcase_gen.run import main
from testcase_gen.tests.conftest import GOLD_DIR, PKG
from testcase_gen.tests.helpers import gold_eval
from testcase_gen.tests.test_write import responder_for_batch
from testcase_gen.tests.writer_fixtures import small_plan

CLEAN_REVIEW = {"ac_coverage": {}, "ui_type_coverage": [], "flags": [], "quality_issues": []}


@pytest.fixture
def env(tmp_path):
    kroot = tmp_path / "knowledge"
    shutil.copytree(PKG / "knowledge", kroot)
    out = tmp_path / "out"
    cfg = load_config(overrides={"llm": {"provider": "fake"}}).with_paths(knowledge=kroot, out=out)
    return cfg, kroot, out


def fake_for(story="AUR-205"):
    f = FakeAdapter()
    f.queue("page_model", gold_eval("page_models")[story])
    f.queue("map_ui", {"names": {}, "assumptions": [], "questions": [
        {"text": "Does TEST_USER have the approver role?", "source": "story", "source_ref": f"{story} OQ1",
         "cases_affected_hint": "approve", "default_label": "blocked"}]})
    f.queue("plan", small_plan(list(gold_eval("acs")[story])))
    f.responder("write", responder_for_batch)
    f.queue("reviewer", CLEAN_REVIEW)
    return f


def test_generate_end_to_end(env):
    cfg, kroot, out = env
    reg_path = kroot / "decisions" / "id_registry.json"
    before = json.loads(reg_path.read_text()) if reg_path.exists() else {}
    client = LLMClient(cfg, fake_for())
    r = generate("AUR-205", cfg, client=client)
    assert r.exit_code == 0 and len(r.cases) == 4 and r.issues == []
    paths = export_results([r], cfg)
    names = sorted(p.name for p in paths)
    assert names == ["AUR-205-review.md", "AUR-205-testcases.json", "AUR-205-testcases.xlsx", "aurora-testcases.xlsx"]
    d = json.loads((out / "AUR-205" / "AUR-205-testcases.json").read_text(encoding="utf-8"))
    assert d["knowledge_hash"] and d["config_hash"] and "plan" in d["prompt_hashes"]
    assert list((out / "AUR-205" / "trace").glob("*.jsonl"))
    wb = load_workbook(out / "aurora-testcases.xlsx")
    assert wb.sheetnames == ["Test Cases", "Summary", "How to use"]
    # registry (tmp knowledge copy) now holds at least the highest case number written, and never goes down;
    # no fixed numbers, so the test does not depend on what the real id_registry.json holds
    after = json.loads(reg_path.read_text())
    top = max(int(c["id"].rsplit("TC", 1)[1]) for c in r.cases)
    assert after["AUR-205"] >= max(top, before.get("AUR-205", 0))
    assert all(after.get(k, 0) >= v for k, v in before.items())


def test_dry_run_writes_nothing(env):
    cfg, kroot, out = env
    generate("AUR-205", cfg, client=LLMClient(cfg, fake_for()), dry_run=True)
    assert not out.exists() or not any(out.rglob("*"))


def test_missing_page_doc_stops(env):
    cfg, kroot, out = env
    shutil.rmtree(kroot / "ui_docs" / "supply-protection")
    with pytest.raises(InputStop):
        generate("AUR-205", cfg, client=LLMClient(cfg, fake_for()))
    assert not out.exists() or not any(out.rglob("*.json"))


def test_check_cli_on_gold(capsys):
    assert main(["check", "--dir", str(GOLD_DIR)]) == 0
    assert "OK" in capsys.readouterr().out
