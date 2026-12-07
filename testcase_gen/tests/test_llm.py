import json

import pytest

from testcase_gen.agent import llm as L
from testcase_gen.agent.config import load_config
from testcase_gen.agent.trace import Trace

SCHEMA = {"type": "object", "required": ["ok"], "properties": {"ok": {"type": "boolean"}}}


def make(tmp_path, *responses, overrides=None):
    cfg = load_config(overrides={"llm": {"provider": "fake", **(overrides or {})}})
    fake = L.FakeAdapter().queue("t", *responses)
    tr = Trace("r", tmp_path / "t.jsonl")
    return L.LLMClient(cfg, fake, tr), tr


def lines(tr):
    tr.close()
    return [json.loads(x) for x in tr.path.read_text(encoding="utf-8").splitlines()]


def test_valid_first_try(tmp_path):
    c, tr = make(tmp_path, '{"ok": true}')
    assert c.complete_json("t", [{"role": "user", "content": "x"}], SCHEMA) == {"ok": True}
    assert len(lines(tr)) == 1


def test_invalid_then_valid(tmp_path):
    c, tr = make(tmp_path, '{"ok": "yes"}', '```json\n{"ok": false}\n```')
    assert c.complete_json("t", [{"role": "user", "content": "x"}], SCHEMA) == {"ok": False}
    recs = lines(tr)
    assert len(recs) == 2 and recs[0]["ok"] is False and recs[1]["ok"] is True
    assert "rejected" in recs[1]["messages"][-1]["content"]


def test_three_invalid_fails(tmp_path):
    c, tr = make(tmp_path, "nope", "{}", '{"ok": 1}')
    with pytest.raises(L.StepFailed):
        c.complete_json("t", [{"role": "user", "content": "x"}], SCHEMA)


def test_budget(tmp_path):
    c, tr = make(tmp_path, '{"ok": true}', '{"ok": true}', overrides={"max_calls_per_story": 1})
    c.complete_json("t", [{"role": "user", "content": "x"}], SCHEMA)
    with pytest.raises(L.BudgetExceeded):
        c.complete_json("t", [{"role": "user", "content": "x"}], SCHEMA)


def test_extra_check_triggers_retry(tmp_path):
    c, tr = make(tmp_path, '{"ok": false}', '{"ok": true}')
    out = c.complete_json("t", [{"role": "user", "content": "x"}], SCHEMA,
                          extra_check=lambda o: [] if o["ok"] else ["ok must be true"])
    assert out == {"ok": True}


def test_render_missing_var(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "PROMPTS_DIR", tmp_path)
    (tmp_path / "_system.md").write_text("sys {{a}}")
    (tmp_path / "s.md").write_text("more\n---user---\nhello {{b}}")
    msgs = L.render("s", {"a": "A", "b": {"k": 1}})
    assert msgs[0]["content"].startswith("sys A") and '"k": 1' in msgs[1]["content"]
    with pytest.raises(KeyError):
        L.render("s", {"a": "A"})
