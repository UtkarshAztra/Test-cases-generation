import json

from testcase_gen.agent.llm import FakeAdapter
from testcase_gen.agent.review_cases import review_loop
from testcase_gen.agent.write_cases import write
from testcase_gen.tests.test_write import ctx_for, responder_for_batch
from testcase_gen.tests.writer_fixtures import case
from testcase_gen.tests.helpers import fake_client

CLEAN_REVIEW = {"ac_coverage": {}, "ui_type_coverage": [], "flags": [], "quality_issues": []}


def seeded(tmp_path):
    """Writer output with three seeded faults: vague word, untagged applies type, uncovered AC2."""
    ctx = ctx_for("AUR-205")
    def faulty(messages):
        out = responder_for_batch(messages)
        for c in out["test_cases"]:
            if c["outline_key"] == "func-ac":
                c["covers"] = ["AC1"]                               # AC2 uncovered
                c["steps"][0]["expected_outcome"] = "The value is saved properly."   # vague word
            if c["outline_key"] == "boundary":
                c["ui_test_types"] = ["Functional (UI behaviour)"]  # Boundary value applies, untagged
        return out
    c = fake_client(tmp_path, FakeAdapter().responder("write", faulty))
    return ctx, c, write(ctx.plan, ctx, c)


def test_seeded_faults_fixed_in_two_rounds(tmp_path):
    ctx, c, cases = seeded(tmp_path)
    ids = {x["outline_key"]: x["id"] for x in cases}
    rev1 = dict(CLEAN_REVIEW, flags=[{"type": "Security", "reason": "no SQL injection case", "fix": "add", "case": None}],
                quality_issues=[{"case": ids["func-ac"], "rule": "No vague words", "detail": "properly", "fix": "exact"}])
    c.adapter.queue("reviewer", rev1, CLEAN_REVIEW)
    fixed = [case("func-ac", ["AC1", "AC2"], ["Functional (UI behaviour)"]),
             case("boundary", [], ["Boundary value"])]
    c.adapter.queue("fix", {"test_cases": fixed})
    logs = []
    cases2, rev, rounds, issues, open_flags = review_loop(cases, ctx, c, 2, log=lambda *a: logs.append(a))
    kinds1 = {i["kind"] for i in rounds[0]["rule_issues"]}
    assert {"coverage", "vague word", "ui type"} <= kinds1
    assert len(rounds) == 2 and issues == [] and open_flags == []
    assert any(a[0] == "dropped_flag" for a in logs)
    assert all(f["type"] != "Security" for r in rounds for f in r["flags"])
    assert [x["id"] for x in cases2] == [x["id"] for x in cases]  # ids kept


def test_never_fixing_stops_at_two_rounds(tmp_path):
    ctx, c, cases = seeded(tmp_path)
    c.adapter.queue("reviewer", CLEAN_REVIEW, CLEAN_REVIEW)
    still_bad = [json.loads(json.dumps(x)) for x in cases if x["outline_key"] in ("func-ac", "boundary")]
    c.adapter.queue("fix", {"test_cases": [{k: v for k, v in x.items() if k not in ("id",)} for x in still_bad]})
    cases2, rev, rounds, issues, open_flags = review_loop(cases, ctx, c, 2)
    assert len(rounds) == 2 and issues and open_flags
    assert all(f["flag"].startswith("Rule issue") for f in open_flags)
