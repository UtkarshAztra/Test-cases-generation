import json

from testcase_gen.agent.llm import FakeAdapter
from testcase_gen.eval.compare_gold import (REMOVED, assign_one_to_one, candidates, judge_story, leakage, load_gold,
                                            score, spot_check_disagreement)
from testcase_gen.tests.helpers import fake_client


def same_id_judge(messages):
    items = json.loads(messages[-1]["content"])
    return {"matches": [{"gold_id": it["gold"]["id"],
                         "match": any(c["id"] == it["gold"]["id"] for c in it["candidates"]),
                         "candidate_id": it["gold"]["id"] if any(c["id"] == it["gold"]["id"] for c in it["candidates"]) else None,
                         "reason": "same id"} for it in items]}


def test_gold_against_itself(tmp_path, gold_dir):
    gold = load_gold(gold_dir)
    assert sum(len(v) for v in gold.values()) == 83
    assert not ({c["id"] for v in gold.values() for c in v} & REMOVED)
    c = fake_client(tmp_path, FakeAdapter().responder("judge", same_id_judge), max_calls_per_story=500)
    verdicts = {st: assign_one_to_one(judge_story(gold[st], gold[st], c)) for st in gold}
    s = score(gold, gold, verdicts)
    assert s["matched"] == 83 and s["overall"] == 1.0
    assert all(v["pct"] == 1.0 for v in s["per_story"].values())
    assert s["priority_agreement"] == 1.0 and s["status_label_agreement"] == 1.0


def test_one_to_one():
    vs = [{"gold_id": "g1", "match": True, "candidate_id": "a1", "reason": ""},
          {"gold_id": "g2", "match": True, "candidate_id": "a1", "reason": ""}]
    out = assign_one_to_one(vs)
    assert out[0]["match"] and not out[1]["match"] and out[1]["candidate_id"] is None


def test_candidates_need_overlap(gold_dir):
    gold = load_gold(gold_dir)
    g = gold["AUR-204"][0]
    other = dict(g, id="X-TC01", covers=["AC99"], ui_test_types=["Responsive"])
    assert candidates(g, [other]) == [] and candidates(g, [g])[0]["id"] == g["id"]


def test_leakage_detected(tmp_path, gold_dir):
    gold = load_gold(gold_dir)
    s = gold["AUR-204"][4]["summary"]
    tr = tmp_path / "AUR-204" / "trace"
    tr.mkdir(parents=True)
    (tr / "t.jsonl").write_text(json.dumps({"step": "write", "messages": [{"role": "user", "content": f"x {s} y"}]}) + "\n")
    assert leakage(tmp_path, gold) == [gold["AUR-204"][4]["id"]]
    (tr / "t.jsonl").write_text(json.dumps({"step": "write", "messages": [{"role": "user", "content": "clean"}]}) + "\n")
    assert leakage(tmp_path, gold) == []


def test_leakage_ignores_agent_echo_but_not_earlier_leak(tmp_path, gold_dir):
    gold = load_gold(gold_dir)
    s = gold["AUR-204"][4]["summary"]
    tr = tmp_path / "AUR-204" / "trace"
    tr.mkdir(parents=True)
    recs = [{"step": "write", "messages": [{"role": "user", "content": "write cases"}], "response": f'{{"summary": "{s}"}}'},
            {"step": "reviewer", "messages": [{"role": "user", "content": f"review: {s}"}], "response": "{}"}]
    (tr / "t.jsonl").write_text("\n".join(json.dumps(r) for r in recs) + "\n")
    assert leakage(tmp_path, gold) == []  # the agent wrote it first; the reviewer prompt only echoes it
    recs.reverse()  # gold text in a prompt before the agent ever produced it -> still leakage
    (tr / "t.jsonl").write_text("\n".join(json.dumps(r) for r in recs) + "\n")
    assert leakage(tmp_path, gold) == [gold["AUR-204"][4]["id"]]


def test_leakage_ignores_knowledge_text(tmp_path, gold_dir):
    gold = load_gold(gold_dir)
    s = gold["AUR-204"][4]["summary"]
    run = tmp_path / "run-1"
    tr = run / "AUR-204" / "trace"
    tr.mkdir(parents=True)
    (tr / "t.jsonl").write_text(json.dumps({"step": "map_ui", "messages": [{"role": "user", "content": f"x {s} y"}]}) + "\n")
    assert leakage(run, gold) == [gold["AUR-204"][4]["id"]]
    (tmp_path / "run-1-knowledge").mkdir()
    (tmp_path / "run-1-knowledge" / "req.md").write_text(f"Requirement: {s}.", encoding="utf-8")
    assert leakage(run, gold) == []


def test_spot_check(tmp_path):
    p = tmp_path / "s.csv"
    p.write_text("run,gold_id,candidate_id,judge_match,judge_reason,person_agrees\nr,g,a,True,x,yes\nr,g2,a2,True,x,no\n")
    assert spot_check_disagreement(p) == 0.5
