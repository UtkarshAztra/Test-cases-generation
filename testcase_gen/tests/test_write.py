import json

from testcase_gen.agent import rules
from testcase_gen.agent.check_rules import check
from testcase_gen.agent.knowledge import Knowledge
from testcase_gen.agent.llm import FakeAdapter
from testcase_gen.agent.write_cases import StoryCtx, batches, fix, write
from testcase_gen.tests.helpers import fake_client, gold_eval, story_input
from testcase_gen.tests.writer_fixtures import case, small_plan


def ctx_for(story="AUR-205", batch=10):
    st = story_input(story)
    acs = [a["id"] for a in st["acceptance_criteria"]]
    return StoryCtx(story=st, page_model=gold_eval("page_models")[story], ui_map={"assumptions": []},
                    plan=small_plan(acs), kn=Knowledge(), settings=rules.load_settings(), batch_size=batch,
                    registry={})


def responder_for_batch(messages):
    """Echo a hand-written case for every outline item in the prompt."""
    text = messages[-1]["content"]
    tail = text.rsplit("OUTLINE ITEMS TO WRITE", 1)[1]
    outline = json.loads(tail.split(chr(10), 1)[1].strip())
    return {"test_cases": [case(o["key"], o["covers"], o["ui_types"]) for o in outline]}


def test_batches_and_write(tmp_path):
    ctx = ctx_for(batch=2)
    plan = ctx.plan
    assert [len(b) for b in batches(plan["outline"], 2)] == [2, 2]
    c = fake_client(tmp_path, FakeAdapter().responder("write", responder_for_batch))
    cases = write(plan, ctx, c)
    assert len(c.adapter.calls) == 2 and len(cases) == 4
    assert [x["id"] for x in cases] == [f"AUR-205-TC{i:02d}" for i in range(1, 5)]
    acs = ctx.acs
    assert check(cases, acs, plan, ctx.settings) == []
    assert cases[0]["description"].startswith("Test ID: AUR-205-TC01\nGoal: prove smoke-open")


def test_twelve_items_batch_five_three_calls(tmp_path):
    ctx = ctx_for(batch=5)
    base = ctx.plan["outline"][1]
    ctx.plan["outline"] = [dict(base, key=f"k{i}") for i in range(12)]
    c = fake_client(tmp_path, FakeAdapter().responder("write", responder_for_batch))
    cases = write(ctx.plan, ctx, c)
    assert len(c.adapter.calls) == 3 and len(cases) == 12


def test_fix_sends_only_named_case(tmp_path):
    ctx = ctx_for()
    c = fake_client(tmp_path, FakeAdapter().responder("write", responder_for_batch))
    cases = write(ctx.plan, ctx, c)
    bad_id = cases[2]["id"]
    fixed_case = case("a11y", [], ["Accessibility"], words="focus is on \"Save\"")
    new_case = case("ac2-extra", ["AC2"], ["Functional (UI behaviour)"])
    c.adapter.queue("fix", {"test_cases": [fixed_case, new_case]})
    out = fix(cases, [{"case": bad_id, "kind": "vague word", "detail": "x"},
                      {"case": None, "kind": "coverage", "detail": "AC2 needs its own case"}], ctx, c)
    sent = c.adapter.calls[-1]["messages"][-1]["content"]
    assert sent.count('"outline_key"') == 1 and '"a11y"' in sent
    assert len(out) == 5 and out[-1]["id"] == "AUR-205-TC05"
    assert {x["id"]: x for x in out}[bad_id]["steps"][0]["expected_outcome"].startswith("The focus")
