"""Open questions chat view (spec Phase1/improvements/open-questions-chat/04, plan T2)."""
from __future__ import annotations

import copy
import json
import re

import pytest

from testcase_gen.agent.trace import clear_secrets, register_secret
from testcase_gen.tests.conftest import PKG, REPO
from testcase_gen.ui import questions as QV


def _q(qid, story="AUR-202", source="reviewer", ref="", text="Some question?", cases=(), **kw):
    q = {"id": qid, "status": "open", "source": source, "source_ref": ref, "story": story, "text": text,
         "cases_affected": list(cases), "default_label": "needs-confirmation" if source != "reviewer" else "open-flag"}
    q.update(kw)
    return q


def _row(key="KAN-5", ik="AUR-202", oqs=(), summary="Plan window"):
    return {"key": key, "internal_key": ik, "summary": summary,
            "story": {"open_questions": [{"id": i, "text": t} for i, t in oqs]}}


def _e(blocks, key="KAN-5"):
    return next(b for b in blocks if b["key"] == key)["entries"]


def test_dedupe_story_oq_by_number():
    stored = [_q("Q11", "AUR-201", "story_oq", "OQ3", "Old wording?"),
              _q("Q23", "AUR-201", "story_oq", "AUR-201 OQ3", "New wording?")]
    b = QV.entries(stored, [_row("KAN-4", "AUR-201", [("OQ3", "Jira wording?")])])
    e = _e(b, "KAN-4")
    assert len(e) == 1 and e[0]["id"] == "Q11" and e[0]["ids"] == ["Q11", "Q23"] and e[0]["text"] == "Old wording?"


def test_ref_with_suffix_maps_to_oq():
    stored = [_q("Q1", "AUR-205", "story_oq", "AUR-205 OQ1 / SP A13")]
    e = _e(QV.entries(stored, [_row("KAN-8", "AUR-205", [("OQ1", "x?")])]), "KAN-8")
    assert [x["id"] for x in e] == ["Q1"] and e[0]["oq"] == "OQ1"


def test_not_stored_oq_and_cases():
    saved = {"AUR-202": [{"id": "AUR-202-TC03", "description": "See AUR-202 OQ1 here.", "covers": ["AC2"]}]}
    e = _e(QV.entries([], [_row(oqs=[("OQ1", "Is it intended?")])], saved))
    assert e[0]["id"] == "AUR-202:OQ1" and e[0]["stored"] is False and e[0]["ids"] == []
    assert e[0]["cases"] == ["AUR-202-TC03"] and e[0]["acs"] == ["AC2"]


def test_same_text_merged_and_source_order():
    stored = [_q("Q40", text="Same  thing?"), _q("Q41", text="same thing?"),
              _q("Q5", source="mapper", ref="page", text="Mapper q?"), _q("Q7", source="test_run", ref="TC1", text="Run q?"),
              _q("Q9", source="story_oq", ref="AUR-202 OQ2", text="OQ q?")]
    e = _e(QV.entries(stored, [_row()]))
    assert [x["source"] for x in e] == ["story_oq", "mapper", "test_run", "reviewer"]
    assert e[-1]["ids"] == ["Q40", "Q41"]


def test_why_and_options():
    stored = [_q("Q1", source="story_oq", ref="AUR-202 OQ2", cases=["AUR-202-TC11"]),
              _q("Q2", source="reviewer", text="Rule issue: x"),
              _q("Q3", source="test_run", ref="AUR-202-TC01", text="Failed?"),
              _q("Q4", source="mapper", ref="map", text="Unclear?", options=["A", "B"])]
    e = {x["id"]: x for x in _e(QV.entries(stored, [_row()]))}
    assert e["Q1"]["why"] == ("Open question written in the story (OQ2). Until answered, 1 case is labelled "
                              "needs-confirmation.") and e["Q1"]["options"] == []
    assert "Review details" in e["Q2"]["why"] and e["Q2"]["options"] == QV.OPTIONS["reviewer"]
    assert e["Q3"]["options"] == QV.OPTIONS["test_run"] and "(AUR-202-TC01)" in e["Q3"]["why"]
    assert e["Q4"]["options"] == ["A", "B"]


def test_acs_from_text_and_covers():
    saved = {"AUR-202": [{"id": "AUR-202-TC01", "covers": ["AC4", "AC10"]}]}
    e = _e(QV.entries([_q("Q1", text="About AC2?", cases=["AUR-202-TC01"])], [_row()], saved))
    assert e[0]["acs"] == ["AC2", "AC4", "AC10"]


def test_counts_order_and_find():
    stored = [_q("Q1"), _q("Q2", "AUR-201", text="Other?")]
    b = QV.entries(stored, [_row("KAN-4", "AUR-201"), _row()])
    assert QV.counts(b, "KAN-5") == {"story": 1, "total": 2}
    assert QV.counts(b, None) == {"story": None, "total": 2}
    assert [x["key"] for x in QV.order(b, "KAN-5")] == ["KAN-5", "KAN-4"]
    blk, e = QV.find(b, "Q2")
    assert blk["key"] == "KAN-4" and e["id"] == "Q2"
    assert QV.find(b, "nope") == (None, None)
    b2 = QV.entries([_q("Q50", source="story_oq", ref="AUR-202 OQ1")], [_row(oqs=[("OQ1", "x?")])])
    assert QV.find(b2, "AUR-202:OQ1")[1]["id"] == "Q50"  # the temporary id still works once stored


def test_answered_story_oq_hides_jira_oq():
    stored = [_q("Q17", source="story_oq", ref="AUR-202 OQ2", status="answered"),
              _q("Q18", source="story_oq", ref="OQ3", status="withdrawn")]
    e = _e(QV.entries(stored, [_row(oqs=[("OQ2", "a?"), ("OQ3", "b?"), ("OQ4", "c?")])]))
    assert [x["id"] for x in e] == ["AUR-202:OQ4"]


def test_answered_and_unlisted_story():
    stored = [_q("Q1", status="answered"), _q("Q2", "AUR-999", text="Lost?")]
    b = QV.entries(stored, [_row()])
    assert _e(b) == [] and b[-1]["key"] == "AUR-999" and b[-1]["entries"][0]["id"] == "Q2"


def test_team_text():
    stored = [_q("Q1", text="Ask me?", cases=["AUR-202-TC11", "AUR-202-TC49"], ask_team="2026-12-10"), _q("Q2", text="Not me?")]
    b = QV.entries(stored, [_row()])
    text, n = QV.team_text(b, "2026-12-10")
    assert n == 1
    assert text == "Questions for the team (TestCase-Gen, 2026-12-10)\n\nKAN-5 · Plan window\n1. Ask me? (cases TC11, TC49)"
    assert QV.team_text(QV.entries([], [_row()]), "x") == ("", 0)


def test_redaction():
    register_secret("T_SECRET", "hunter2-secret")
    try:
        e = _e(QV.entries([_q("Q1", text="Login with hunter2-secret or a@corp.io, not you@example.com?")], [_row()]))
        assert "hunter2" not in e[0]["text"] and "[REDACTED:T_SECRET]" in e[0]["text"]
        assert "a@corp.io" not in e[0]["text"] and "you@example.com" in e[0]["text"]
    finally:
        clear_secrets()


@pytest.mark.parametrize("bad", [None, "x", [None, 3, {"id": "Q1"}], [{"id": "Q1", "status": "open", "story": None}]])
def test_malformed_never_raises(bad):
    b = QV.entries(bad, [None, {"key": "KAN-5", "story": {"open_questions": [None, {"id": "bad"}]}}], "x")
    assert isinstance(b, list)
    assert isinstance(QV.counts(b, "KAN-5"), dict) and isinstance(QV.team_text(b, "d"), tuple)


def test_pure():
    stored, rows = [_q("Q1", ask_team="d")], [_row(oqs=[("OQ1", "x?")])]
    s0, r0 = copy.deepcopy(stored), copy.deepcopy(rows)
    QV.team_text(QV.entries(stored, rows), "d")
    assert stored == s0 and rows == r0


def test_real_counts_if_present():
    cache = REPO / "out" / "_ui" / "stories.json"
    if not cache.exists():
        pytest.skip("out/_ui/stories.json not present")
    stored = json.loads((PKG / "knowledge" / "decisions" / "questions.json").read_text(encoding="utf-8"))
    rows = json.loads(cache.read_text(encoding="utf-8"))["stories"]
    # independent count (does not use questions.py)
    want = {}
    for r in rows:
        ik = r["internal_key"]
        groups = set()
        for q in stored:
            if q["story"] in (ik, r["key"]) and q["status"] == "open":
                m = re.search(r"\bOQ\d+\b", q.get("source_ref") or "") if q["source"] == "story_oq" else None
                groups.add(("oq", m.group(0)) if m else ("t", re.sub(r"\s+", " ", q["text"].lower()).strip()))
        groups |= {("oq", o["id"]) for o in (r.get("story") or {}).get("open_questions") or []}
        want[r["key"]] = len(groups)
    b = QV.entries(stored, rows, {})
    got = {x["key"]: len(x["entries"]) for x in b if x["entries"] or x["key"] in want}
    assert got == want
    if want != {"KAN-4": 16, "KAN-5": 11, "KAN-6": 7, "KAN-7": 7, "KAN-8": 13}:
        pytest.skip(f"questions changed since 2026-12-10: {want}")
    assert QV.counts(b, "KAN-5") == {"story": 11, "total": 54}
