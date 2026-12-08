"""Quality judge (no gold): batching, code checks and the summary counts, with a fake judge."""
import json
import shutil

from testcase_gen.agent.config import load_config
from testcase_gen.eval import quality
from testcase_gen.tests.conftest import PKG
from testcase_gen.tests.writer_fixtures import case


def _run(tmp_path, n=10):
    kroot = tmp_path / "run-1-knowledge"
    shutil.copytree(PKG / "knowledge", kroot)
    run = tmp_path / "run-1"
    cases = [dict(case(f"k{i}", ["AC1"], ["Functional (UI behaviour)"]), id=f"AUR-205-TC{i:02d}",
                  description="d") for i in range(1, n + 1)]
    cases[0]["covers"] = []  # no AC listed: the code marks it not linked whatever the judge says
    (run / "AUR-205").mkdir(parents=True)
    (run / "AUR-205" / "AUR-205-testcases.json").write_text(
        json.dumps({"story": "AUR-205", "test_cases": cases}), encoding="utf-8")
    return run, kroot


def test_score_quality_with_fake_judge(tmp_path, monkeypatch):
    run, kroot = _run(tmp_path)
    seen = []

    def judge(messages):
        ids = [c["id"] for c in json.loads(messages[1]["content"].split("CASES TO REVIEW:\n", 1)[1])]
        seen.append(ids)
        return {"cases": [{"id": i, "ac_linked": True, "expected_correct": i != "AUR-205-TC03",
                           "steps_runnable": True, "in_scope": True,
                           "duplicate_of": "AUR-205-TC02" if i == "AUR-205-TC04" else None,
                           "problems": ""} for i in ids]}
    from testcase_gen.agent import llm
    fake = llm.FakeAdapter().responder("judge", judge)
    monkeypatch.setattr(quality, "get_client", lambda cfg, tr: llm.LLMClient(cfg, fake, tr))
    cfg = load_config(overrides={"llm": {"provider": "fake"}})
    q = quality.score_quality(cfg, run, ["AUR-205"], kroot)
    assert [len(b) for b in seen] == [8, 2]
    s = q["per_story"]["AUR-205"]
    assert (s["cases"], s["good"], s["wrong_expected"], s["duplicates"], s["not_linked"]) == (10, 7, 1, 1, 1)
    assert q["pct"] == 0.7 and (run / "quality.json").exists() and (run / "quality-trace.jsonl").exists()
