import json

import pytest

from testcase_gen.agent.config import load_config
from testcase_gen.agent.knowledge import Knowledge
from testcase_gen.agent.llm import FakeAdapter, get_client
from testcase_gen.agent.page_model import build_page_model, sources_for, verify_messages
from testcase_gen.agent.trace import Trace
from testcase_gen.tests.helpers import fake_client, gold_eval, story_input


def test_gold_page_model_verbatim():
    kn = Knowledge()
    for key in ("AUR-201", "AUR-204"):
        pm = json.loads(json.dumps(gold_eval("page_models")[key]))
        assert verify_messages(pm, sources_for(story_input(key), kn)) == [], key


def test_invented_message_warns():
    kn = Knowledge()
    pm = json.loads(json.dumps(gold_eval("page_models")["AUR-201"]))
    pm["messages"].append({"text": "Welcome back, superstar!", "where": "page"})
    w = verify_messages(pm, sources_for(story_input("AUR-201"), kn))
    assert len(w) == 1 and "superstar" in w[0] and pm["warnings"] == w


def test_build_with_fake(tmp_path):
    gold = gold_eval("page_models")["AUR-201"]
    client = fake_client(tmp_path, FakeAdapter().queue("page_model", gold))
    pm = build_page_model(story_input("AUR-201"), client, Knowledge())
    assert pm["story"] == "AUR-201" and pm["warnings"] == []
    msgs = client.adapter.calls[0]["messages"]
    assert "Sign in" in msgs[1]["content"] and "AUR-204" in msgs[0]["content"]  # AUR-204 used as shape example


@pytest.mark.live
@pytest.mark.parametrize("key", ["AUR-201", "AUR-202", "AUR-203", "AUR-204", "AUR-205"])
def test_live_page_models(tmp_path, key):
    cfg = load_config()
    client = get_client(cfg, Trace("live", tmp_path / "t.jsonl"))
    pm = build_page_model(story_input(key), client, Knowledge())
    assert pm["story"] == key
    print(key, len(pm["fields"]), len(pm["messages"]), pm["warnings"])
