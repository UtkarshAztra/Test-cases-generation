import copy
import json
import shutil

import pytest

from testcase_gen.agent import schemas
from testcase_gen.agent.config import load_config
from testcase_gen.agent.human_loop import (AlreadyAnswered, affected_stories, collect_questions, diff_versions,
                                           mark_ask_team, parse_answer, record_answer, record_decision,
                                           stories_to_regenerate)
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


# ---------------------------------------------------------------- UI chat (spec Phase1/improvements/open-questions-chat/04)
ANSWER = ("Decided: Space-only email is refused client-side.\nWhy: Team answer.\n"
          "Changed: AUR-201-TC10\n")


def _qs(kroot):
    return json.loads((kroot / "decisions" / "questions.json").read_text(encoding="utf-8"))


def test_record_answer_matches_record_decision(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    shutil.copytree(PKG / "knowledge", a)
    shutil.copytree(PKG / "knowledge", b)
    for k in (a, b):
        collect_questions([result_201()], path=k / "decisions" / "questions.json")
    f = tmp_path / "answer.md"
    f.write_text(ANSWER, encoding="utf-8")
    qid = _qs(a)[-1]["id"]
    da = record_decision(qid, f, kn_root=a)
    db = record_answer(qid, parse_answer(ANSWER), kn_root=b)
    assert da == db
    for name in ("questions.json", "decisions.json", "questions.md", "decisions.md"):
        assert (a / "decisions" / name).read_text(encoding="utf-8") == (b / "decisions" / name).read_text(encoding="utf-8")


def test_record_answer_also_closes_repeats(kroot):
    collect_questions([result_201()], path=kroot / "decisions" / "questions.json")
    opened = [q["id"] for q in _qs(kroot) if q["status"] == "open"]
    first, second, third = opened[-3:]
    record_answer(third, parse_answer(ANSWER), kn_root=kroot)  # third is answered first
    third_dec = next(q for q in _qs(kroot) if q["id"] == third)["decision"]
    d = record_answer(first, parse_answer(ANSWER), kn_root=kroot, also=[second, third])
    by = {q["id"]: q for q in _qs(kroot)}
    assert by[first]["decision"] == by[second]["decision"] == d["id"]
    assert by[second]["status"] == "answered"
    assert by[third]["decision"] == third_dec  # already answered: left alone


def test_record_answer_already_answered(kroot):
    collect_questions([result_201()], path=kroot / "decisions" / "questions.json")
    qid = _qs(kroot)[-1]["id"]
    record_answer(qid, parse_answer(ANSWER), kn_root=kroot)
    with pytest.raises(AlreadyAnswered):
        record_answer(qid, parse_answer(ANSWER), kn_root=kroot)
    with pytest.raises(KeyError):
        record_answer("Q99999", parse_answer(ANSWER), kn_root=kroot)


def test_mark_ask_team_on_off(kroot):
    collect_questions([result_201()], path=kroot / "decisions" / "questions.json")
    qid = next(q["id"] for q in _qs(kroot) if q["status"] == "open")
    md = kroot / "decisions" / "questions.md"
    mark_ask_team([qid], True, kn_root=kroot)
    q = next(q for q in _qs(kroot) if q["id"] == qid)
    assert q["ask_team"] and q["status"] == "open" and schemas.validate("question", q) == []
    assert f"**{qid}**" in md.read_text(encoding="utf-8") and "(ask the team)" in md.read_text(encoding="utf-8")
    mark_ask_team([qid], False, kn_root=kroot)
    q = next(q for q in _qs(kroot) if q["id"] == qid)
    assert "ask_team" not in q
    assert not any(f"**{qid}**" in line and "(ask the team)" in line for line in md.read_text(encoding="utf-8").splitlines())
    with pytest.raises(KeyError):
        mark_ask_team(["Q99999"], True, kn_root=kroot)


def test_lock_answer_and_collect_concurrently(kroot):
    import threading
    path = kroot / "decisions" / "questions.json"
    collect_questions([result_201()], path=path)
    qid = next(q["id"] for q in _qs(kroot) if q["status"] == "open")
    errors = []

    def collect():
        try:
            for i in range(20):
                r = result_201()
                r.questions = [{"text": f"New question {i}?", "source": "story", "source_ref": f"AUR-201 X{i}"}]
                collect_questions([r], path=path)
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    def mark():
        try:
            for i in range(20):
                mark_ask_team([qid], i % 2 == 0, kn_root=kroot)
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    ts = [threading.Thread(target=collect), threading.Thread(target=mark)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert errors == []
    qs = _qs(kroot)
    assert all(schemas.validate("question", q) == [] for q in qs)
    assert len({q["id"] for q in qs}) == len(qs)
    assert sum(q["text"].startswith("New question") for q in qs) == 20
