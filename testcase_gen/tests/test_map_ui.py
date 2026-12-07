import json

import pytest

from testcase_gen.agent.config import load_config
from testcase_gen.agent.knowledge import Knowledge
from testcase_gen.agent.llm import FakeAdapter, StepFailed, get_client
from testcase_gen.agent.map_ui import map_ui
from testcase_gen.agent.page_model import build_page_model
from testcase_gen.agent.trace import Trace
from testcase_gen.tests.helpers import fake_client, gold_eval, story_input

FIX = {"names": {"sign-in button": "Sign in"},
       "assumptions": [{"id": "Login A1", "text": "Login failed for every refusal", "source": "page.md#Assumptions"},
                       {"id": "Login A1", "text": "dup", "source": "x"},
                       {"id": "Login A3", "text": "lockout defaults", "source": "page.md#Assumptions"}],
       "questions": [{"text": "Should a space-only email be refused client-side?", "source": "story",
                      "source_ref": "AUR-201 OQ2", "cases_affected_hint": "email validation",
                      "default_label": "needs-confirmation"}]}


def test_map_ui_dedupe(tmp_path):
    pm = gold_eval("page_models")["AUR-201"]
    c = fake_client(tmp_path, FakeAdapter().queue("map_ui", FIX))
    out = map_ui(pm, story_input("AUR-201"), Knowledge(), c)
    ids = [a["id"] for a in out["assumptions"]]
    assert ids[:2] == ["Login A1", "Login A3"] and len(ids) == len(set(ids))  # referenced page-doc ones appended
    assert out["questions"][0]["id"] == "tmp-1"


def test_missing_source_reasks(tmp_path):
    bad = json.loads(json.dumps(FIX))
    bad["questions"][0]["source"] = ""
    pm = gold_eval("page_models")["AUR-201"]
    c = fake_client(tmp_path, FakeAdapter().queue("map_ui", bad, bad, bad))
    with pytest.raises(StepFailed):
        map_ui(pm, story_input("AUR-201"), Knowledge(), c)


def test_answered_question_dropped(tmp_path, monkeypatch):
    kn = Knowledge()
    monkeypatch.setattr(kn, "questions", lambda: [{"id": "Q1", "status": "answered", "story": "AUR-201",
                                                   "source_ref": "AUR-201 OQ2", "text": "x"}])
    c = fake_client(tmp_path, FakeAdapter().queue("map_ui", FIX))
    out = map_ui(gold_eval("page_models")["AUR-201"], story_input("AUR-201"), kn, c)
    assert out["questions"] == []


@pytest.mark.live
def test_live_map_ui_201(tmp_path):
    c = get_client(load_config(), Trace("live", tmp_path / "t.jsonl"))
    kn = Knowledge()
    st = story_input("AUR-201")
    out = map_ui(build_page_model(st, c, kn), st, kn, c)
    ids = [a["id"] for a in out["assumptions"]]
    assert "Login A1" in ids
    print(ids, [q.get("source_ref") for q in out["questions"]])
