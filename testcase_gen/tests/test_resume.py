"""Resume from disk: a stopped story continues from its saved trace and gives the same output."""
import json
import shutil

from testcase_gen.agent.config import load_config
from testcase_gen.agent.llm import FakeAdapter, LLMClient
from testcase_gen.agent.pipeline import generate
from testcase_gen.agent.resume import ReplayIndex
from testcase_gen.tests.conftest import PKG
from testcase_gen.tests.test_pipeline import CLEAN_REVIEW, fake_for
from testcase_gen.tests.test_write import responder_for_batch


def _cfg(tmp_path, name):
    kroot = tmp_path / f"knowledge-{name}"
    shutil.copytree(PKG / "knowledge", kroot)
    out = tmp_path / f"out-{name}"
    return load_config(overrides={"llm": {"provider": "fake"}}).with_paths(knowledge=kroot, out=out), out


def test_resume_replays_saved_steps_and_gives_same_output(tmp_path):
    cfg_a, out_a = _cfg(tmp_path, "a")
    full = generate("AUR-205", cfg_a, client=LLMClient(cfg_a, fake_for()))
    # intermediate results are on disk as soon as they exist
    steps = sorted(p.name for p in (out_a / "AUR-205" / "steps").glob("*.json"))
    assert steps[:4] == ["1-page-model.json", "2-ui-map.json", "3-plan.json", "4-cases-written.json"]
    assert "5-review-round-1.json" in steps

    # simulate a run that stopped after the plan step (last line cut off mid-write)
    cfg_b, out_b = _cfg(tmp_path, "b")
    src = next((out_a / "AUR-205" / "trace").glob("*.jsonl")).read_text(encoding="utf-8").splitlines()
    keep, seen_plan = [], False
    for line in src:
        rec = json.loads(line)
        if seen_plan and "messages" in rec:
            break
        keep.append(line)
        seen_plan = seen_plan or rec.get("step") == "plan"
    tdir = out_b / "AUR-205" / "trace"
    tdir.mkdir(parents=True)
    (tdir / "stopped.jsonl").write_text("\n".join(keep) + "\n" + '{"step": "write", "messa', encoding="utf-8")

    # page_model, map_ui and plan have no fake answers: they can only come from the saved trace
    fake = FakeAdapter().responder("write", responder_for_batch).queue("reviewer", CLEAN_REVIEW)
    client = LLMClient(cfg_b, fake)
    resumed = generate("AUR-205", cfg_b, client=client, resume=True)
    assert client.replayed == 3
    assert {c["step"] for c in fake.calls} == {"write", "reviewer"}
    assert json.dumps(resumed.cases, sort_keys=True) == json.dumps(full.cases, sort_keys=True)
    assert resumed.plan == full.plan
    # replayed calls are marked in the new trace so they are not counted twice
    new = [json.loads(x) for tf in tdir.glob("*.jsonl") if tf.name != "stopped.jsonl"
           for x in tf.read_text(encoding="utf-8").splitlines()]
    assert sum(1 for r in new if r.get("replayed")) == 3


def test_no_resume_by_default(tmp_path):
    cfg, out = _cfg(tmp_path, "c")
    generate("AUR-205", cfg, client=LLMClient(cfg, fake_for()))
    fake = fake_for()
    client = LLMClient(cfg, fake)
    generate("AUR-205", cfg, client=client)  # same out dir, no resume: every call goes to the model
    assert client.replayed == 0 and any(c["step"] == "plan" for c in fake.calls)


def test_replay_index_uses_each_record_once(tmp_path):
    msgs = [{"role": "user", "content": "x"}]
    rec = {"step": "plan", "model": "m", "messages": msgs, "response": "{}"}
    (tmp_path / "t.jsonl").write_text(json.dumps(rec) + "\n" + json.dumps(dict(rec, replayed=True)) + "\n",
                                      encoding="utf-8")
    idx = ReplayIndex(tmp_path)
    assert idx.size == 1
    assert idx.take("plan", "m", msgs)["response"] == "{}"
    assert idx.take("plan", "m", msgs) is None
    assert idx.take("write", "m", msgs) is None


def test_masked_answer_is_not_replayed(tmp_path):
    msgs = [{"role": "user", "content": "x"}]
    rec = {"step": "plan", "model": "m", "messages": msgs, "response": '{"who": "[EMAIL]"}'}
    (tmp_path / "t.jsonl").write_text(json.dumps(rec) + "\n", encoding="utf-8")
    assert ReplayIndex(tmp_path).take("plan", "m", msgs) is None
