"""Shared test helpers: fake LLM client, gold loaders, story inputs."""
from __future__ import annotations

import json

from testcase_gen.agent.config import load_config
from testcase_gen.agent.llm import FakeAdapter, LLMClient
from testcase_gen.agent.trace import Trace
from testcase_gen.tests.conftest import GOLD_DIR, PKG

GOLD_EVAL = PKG / "eval" / "gold"


def fake_client(tmp_path, adapter: FakeAdapter | None = None, **llm_over) -> LLMClient:
    cfg = load_config(overrides={"llm": {"provider": "fake", **llm_over}})
    return LLMClient(cfg, adapter or FakeAdapter(), Trace("test", tmp_path / "trace.jsonl"))


def gold_file(story: str) -> dict:
    return json.loads((GOLD_DIR / f"{story}-testcases.json").read_text(encoding="utf-8"))


def gold_eval(name: str) -> dict:
    return json.loads((GOLD_EVAL / f"{name}.json").read_text(encoding="utf-8"))


def story_input(key: str) -> dict:
    """Story input built from the Jira file with the real story reader."""
    from testcase_gen.agent import read_story
    return read_story.read_one(PKG / "knowledge" / "jira" / "aurora-jira-stories-real.json", key,
                               knowledge_root=PKG / "knowledge")
