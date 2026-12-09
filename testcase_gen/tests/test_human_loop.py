import copy
import json
import shutil

import pytest

from testcase_gen.agent import schemas
from testcase_gen.agent.config import load_config
from testcase_gen.agent.human_loop import (AlreadyAnswered, affected_stories, collect_questions, diff_versions,
                                           parse_answer, record_decision, stories_to_regenerate)
from testcase_gen.agent.result import StoryResult
from testcase_gen.run import main
from testcase_gen.tests.conftest import PKG
from testcase_gen.tests.helpers import gold_file, story_input


@pytest.fixture
def kroot(tmp_path):
    d = tmp_path / "knowledge"
    shutil.copytree(PKG / "knowledge", d)
    return d


def result_201() -> StoryResult:
    g = gold_file("AUR-201")
    r = StoryResult.from_testcase_file(g, story_input("AUR-201"))
    r.questions = [{"text": oq["text"], "source": "story", "source_ref": f"AUR-201 {oq['id']}",
                    "default_label": "needs-confirmation"} for oq in r.story.get("open_questions", [])]
    r.open_flags = [{"flag": "AC4 locked-account message has no case", "detail": "see AUR-201-TC29", "action": "x"}]
    return r


def test_collect_questions_dedupe_and_ids(kroot):
    path = kroot / "decisions" / "questions.json"
    path.write_text("[]", encoding="utf-8")      # start empty (tmp copy only), whatever the real file holds
    r = result_201()
    qs = collect_questions([r], path=path)
    n_oq = len(r.story.get("open_questions", []))
    assert len(qs) == n_oq + 1 and [q["id"] for q in qs] == [f"Q{i}" for i in range(1, n_oq + 2)]
    assert all(schemas.validate("question", q) == [] for q in qs)
    assert any(q["source"] == "story_oq" and q["cases_affected"] for q in qs)  # OQ cited by gold descriptions
    again = collect_questions([r], path=path)
    assert [q["id"] for q in again] == [q["id"] for q in qs]
    run = [{"test_id": "AUR-201-TC10", "story": "AUR-201", "result": "Fail", "failed_at_step": 2,
            "expected": "required", "actual": "Login failed"}]
    third = collect_questions([r], run, path=path)
    assert len(third) == len(qs) + 1 and third[-1]["source"] == "test_run"
    assert (kroot / "decisions" / "questions.md").exists()


def test_decide(kroot, tmp_path):
    collect_questions([result_201()], path=kroot / "decisions" / "questions.json")
    ans = tmp_path / "answer.md"
    ans.write_text("Decided: Space-only email is refused client-side with \"Email is required\".\n"
                   "Why: Team answer, round 4.\nLabelled known-defect: AUR-201-TC10\n", encoding="utf-8")
    d = record_decision("Q1", ans, kn_root=kroot)
    assert d["id"] == "D-016" and d["question"] == "Q1" and schemas.validate("decision", d) == []
    assert d["cases_affected"]["labelled"] == {"known-defect": ["AUR-201-TC10"]}
    qs = json.loads((kroot / "decisions" / "questions.json").read_text(encoding="utf-8"))
    assert qs[0]["status"] == "answered" and qs[0]["decision"] == "D-016"
    with pytest.raises(AlreadyAnswered):
        record_decision("Q1", ans, kn_root=kroot)
    # CLI path on the same tmp copy
    collect_questions([result_201()], path=kroot / "decisions" / "questions.json")
    assert main(["--knowledge", str(kroot), "decide", "--id", "Q2", "--file", str(ans)]) == 0
    assert main(["--knowledge", str(kroot), "decide", "--id", "Q2", "--file", str(ans)]) == 1


def test_parse_answer_requires_fields():
    with pytest.raises(ValueError):
        parse_answer("Decided: x\n")


def test_affected_and_pending(kroot, tmp_path):
    out = tmp_path / "out"
    for st in ("AUR-201", "AUR-204"):
        g = gold_file(st)
        g["decisions_applied"] = [f"D-{i:03d}" for i in range(1, 16)]
        (out / st).mkdir(parents=True)
        (out / st / f"{st}-testcases.json").write_text(json.dumps(g), encoding="utf-8")
    cfg = load_config().with_paths(knowledge=kroot, out=out)
    assert stories_to_regenerate(cfg) == []
    decs = json.loads((kroot / "decisions" / "decisions.json").read_text(encoding="utf-8"))
    decs.append({"id": "D-016", "date": "2026-12-04", "question": "Q9", "decided": "x", "why": "y",
                 "stories": ["AUR-204"], "pages": [], "cases_affected": {"removed": [], "changed": [],
                                                                        "labelled": {}}})
    (kroot / "decisions" / "decisions.json").write_text(json.dumps(decs), encoding="utf-8")
    assert stories_to_regenerate(cfg) == ["AUR-204"]
    assert affected_stories([{"stories": [], "cases_affected": {"removed": ["AUR-203-TC11"]}}]) == ["AUR-203"]


def test_diff_versions():
    prev = gold_file("AUR-204")["test_cases"]
    new = copy.deepcopy(prev)
    tc17 = next(c for c in new if c["id"] == "AUR-204-TC17")
    tc17["labels"] = [x if x != "needs-confirmation" else "known-defect" for x in tc17["labels"]]
    new = [c for c in new if c["id"] != "AUR-204-TC21"]
    d = diff_versions(prev, new)
    assert list(d["relabelled"]) == ["AUR-204-TC17"] and d["removed"] == ["AUR-204-TC21"]
    assert d["added"] == [] and d["changed"] == {}
