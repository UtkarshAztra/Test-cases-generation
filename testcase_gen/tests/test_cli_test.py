"""T42 CLI: `testcase-gen test` dry run writes scripts + APPROVAL.md; live run refused until approved."""
import argparse
import json

from testcase_gen.agent.config import load_config
from testcase_gen.agent.llm import FakeAdapter, LLMClient
from testcase_gen.runner import translate as T
from testcase_gen.runner.cli_test import run_test
from testcase_gen.tests.test_translate import CASE, PAGE, _fx


def _setup(tmp_out):
    d = tmp_out / "AUR-201"
    d.mkdir()
    case = {k: v for k, v in CASE.items() if k not in ("story", "page_model")}
    (d / "AUR-201-testcases.json").write_text(json.dumps(
        {"story": "AUR-201", "page_model": PAGE, "test_cases": [case]}), encoding="utf-8")
    cfg = load_config(overrides={"llm": {"provider": "fake"}}).with_paths(out=tmp_out)
    fake = FakeAdapter().queue("translate", _fx("valid_tc03.json"))
    return cfg, LLMClient(cfg, fake), fake


def _args(**kw):
    base = dict(story="AUR-201", all=False, dry_run=False, include_irreversible=False, allow_lockout=False,
                cases=None, run_fields=None)
    base.update(kw)
    return argparse.Namespace(**base)


def test_dry_run_writes_scripts_and_approval(tmp_out):
    cfg, client, fake = _setup(tmp_out)
    assert run_test(_args(dry_run=True), cfg, client=client) == 0
    assert (tmp_out / "AUR-201" / "scripts" / "AUR-201-TC03.json").exists()
    assert "| AUR-201-TC03 |" in (tmp_out / "AUR-201" / "scripts" / "APPROVAL.md").read_text(encoding="utf-8")
    assert len(fake.calls) == 1


def test_live_run_refused_until_approved(tmp_out):
    cfg, client, _ = _setup(tmp_out)

    class NoBrowser:  # run must never reach the browser
        def __getattr__(self, n):
            raise AssertionError("browser used before approval")

    assert run_test(_args(), cfg, client=client, browser=NoBrowser()) == 2
    assert not T.is_approved("AUR-201", tmp_out)
    assert not (tmp_out / "runs").exists()


def test_no_input_is_exit_1(tmp_out):
    cfg = load_config(overrides={"llm": {"provider": "fake"}}).with_paths(out=tmp_out)
    assert run_test(_args(story="AUR-209"), cfg, client=object()) == 1
