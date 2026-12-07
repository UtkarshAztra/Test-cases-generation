import pytest

from testcase_gen.agent.config import load_config
from testcase_gen.agent.llm import get_client
from testcase_gen.agent.trace import Trace

pytestmark = pytest.mark.live


def test_databricks_roundtrip(tmp_path):
    cfg = load_config()
    tr = Trace("live", tmp_path / "t.jsonl")
    c = get_client(cfg, tr)
    out = c.complete_json("t", [{"role": "user", "content": 'Return {"ok": true} as JSON.'}],
                          {"type": "object", "required": ["ok"], "properties": {"ok": {"type": "boolean"}}})
    assert out["ok"] is True
    assert c.tokens_in > 0 and c.tokens_out > 0
