"""Quality score: an LLM judge checks every agent case on its own, without the gold set.

A case is good when all of these hold:
- ac_linked: it lists real AC ids of the story and really checks that behaviour;
- expected_correct: every expected result agrees with the story, its ACs, the page doc and the team
  decisions / assumptions;
- steps_runnable: a tester can do every step on the UI from the text alone;
- not a duplicate of an earlier case of the same story;
- in_scope: UI only, and only in-scope UI test types.
Results go to <run>/quality.json; the judge's calls to <run>/quality-trace.jsonl.
"""
from __future__ import annotations

import json
from pathlib import Path

from testcase_gen.agent import rules
from testcase_gen.agent.knowledge import Knowledge
from testcase_gen.agent.llm import get_client
from testcase_gen.agent.read_story import read_one
from testcase_gen.agent.trace import Trace, new_run_id
from testcase_gen.eval.compare_gold import load_agent

BATCH = 8
REPO = Path(__file__).resolve().parents[2]
ASSUMPTIONS = REPO / "My_docs" / "assumptions.md"
CHECKS = ("ac_linked", "expected_correct", "steps_runnable", "in_scope")

SCHEMA = {"type": "object", "required": ["cases"], "properties": {"cases": {"type": "array", "items": {
    "type": "object", "required": ["id", *CHECKS, "duplicate_of", "problems"],
    "properties": {"id": {"type": "string"}, **{k: {"type": "boolean"} for k in CHECKS},
                   "duplicate_of": {"type": ["string", "null"]}, "problems": {"type": "string"}}}}}}

SYSTEM = """You review UI test cases that an agent wrote for one Jira story. There is no reference answer: judge each case on its own merits against the story, the page documentation and the team decisions given below.

For every case in CASES TO REVIEW answer:
- ac_linked: true when `covers` names acceptance criteria of this story and the case really checks the behaviour of at least one of them. False when covers is empty or names criteria the case does not check.
- expected_correct: true when every expected outcome agrees with the story, its acceptance criteria, the page documentation and the team decisions/assumptions. Where an open question is unanswered, the intended behaviour stated in the story counts as correct. False when any expected outcome is wrong, contradicts a source or invents behaviour the sources do not support.
- steps_runnable: true when a tester who has never seen the app can do every step on the UI from the text alone (concrete actions on named on-screen elements, with the data to use). False for vague, missing or non-UI steps.
- duplicate_of: the id of an EARLIER case in ALL CASES OF THIS STORY that checks the same scenario (same goal, same key condition, same key expected result); null when the case adds something of its own.
- in_scope: true when the case tests only through the UI and its test types are in this list: {in_scope}. False for API/backend, database, security, performance/load and other out-of-scope checks.
- problems: one short sentence naming what is wrong, or "" when nothing is.

Answer exactly once for every case id in CASES TO REVIEW.
Output JSON: {{"cases": [{{"id", "ac_linked", "expected_correct", "steps_runnable", "duplicate_of", "in_scope", "problems"}}]}}"""

USER = """STORY:
{story}

PAGE DOCUMENTATION:
{page}

TEAM DECISIONS (knowledge pack):
{decisions}

ASSUMPTIONS AND DECISIONS (team document):
{assumptions}

ALL CASES OF THIS STORY (id, summary, covers), in order:
{index}

CASES TO REVIEW:
{cases}"""


def _case_text(c: dict) -> dict:
    return {"id": c["id"], "summary": c["summary"], "covers": c.get("covers", []),
            "ui_test_types": c.get("ui_test_types", []), "priority": c.get("priority"),
            "labels": c.get("labels", []), "description": c.get("description", ""),
            "steps": [f"{s['step_no']}. {s['step_description']} | data: {s.get('input_data', '')} "
                      f"=> expected: {s['expected_outcome']}" for s in c.get("steps", [])]}


def judge_story_quality(story: dict, cases: list[dict], kn: Knowledge, client) -> list[dict]:
    label = (story.get("page_labels") or [""])[0]
    page = kn.page_doc(label).text if label and kn.has_page(label) else "(no page doc)"
    ctx = {"story": json.dumps({k: story.get(k) for k in ("key", "summary", "description", "acceptance_criteria",
                                                          "open_questions") if k in story}, ensure_ascii=False, indent=1),
           "page": page, "decisions": json.dumps(kn.decisions(story=story["key"]), ensure_ascii=False, indent=1),
           "assumptions": ASSUMPTIONS.read_text(encoding="utf-8") if ASSUMPTIONS.exists() else "(none)",
           "index": "\n".join(f"{c['id']} | {c['summary']} | {', '.join(c.get('covers', []))}" for c in cases)}
    system = SYSTEM.format(in_scope=", ".join(rules.FLAGGED_UI_TYPES))
    out: list[dict] = []
    ac_ids = {a["id"] for a in story.get("acceptance_criteria", [])}
    for i in range(0, len(cases), BATCH):
        chunk = cases[i:i + BATCH]
        ids = [c["id"] for c in chunk]
        msgs = [{"role": "system", "content": system},
                {"role": "user", "content": USER.format(**ctx, cases=json.dumps([_case_text(c) for c in chunk],
                                                                               ensure_ascii=False, indent=1))}]

        def check(o, ids=ids):
            got = [x["id"] for x in o["cases"]]
            return [] if sorted(got) == sorted(ids) else [f"answer exactly once for each case id: {ids}"]
        res = client.complete_json("judge", msgs, SCHEMA, extra_check=check)
        by_id = {x["id"]: x for x in res["cases"]}
        for c in chunk:
            v = dict(by_id[c["id"]])
            if not set(c.get("covers", [])) & ac_ids:  # code check: no real AC id listed
                v["ac_linked"] = False
            if v.get("duplicate_of") not in {x["id"] for x in cases} or v.get("duplicate_of") == c["id"]:
                v["duplicate_of"] = None
            v["good"] = all(v[k] for k in CHECKS) and not v["duplicate_of"]
            out.append(v)
    return out


def summarize(verdicts: list[dict]) -> dict:
    n = len(verdicts)
    good = sum(1 for v in verdicts if v["good"])
    return {"cases": n, "good": good, "pct": (good / n) if n else None,
            "wrong_expected": sum(1 for v in verdicts if not v["expected_correct"]),
            "not_linked": sum(1 for v in verdicts if not v["ac_linked"]),
            "not_runnable": sum(1 for v in verdicts if not v["steps_runnable"]),
            "duplicates": sum(1 for v in verdicts if v["duplicate_of"]),
            "out_of_scope": sum(1 for v in verdicts if not v["in_scope"])}


def score_quality(cfg, run_dir: Path, stories: list[str], knowledge_dir: Path | None = None) -> dict:
    """Judge every agent case of the given stories in run_dir; writes quality.json and returns it."""
    run_dir = Path(run_dir)
    kroot = Path(knowledge_dir or run_dir.parent / f"{run_dir.name}-knowledge")
    kcfg = cfg.with_paths(knowledge=kroot)
    kn = Knowledge(kroot)
    agent = load_agent(run_dir)
    tr = Trace(new_run_id(), run_dir / "quality-trace.jsonl")
    client = get_client(kcfg, tr)
    client.start_story("quality", tr)
    client.cfg = kcfg.with_overrides({"llm": {"max_calls_per_story": 300}})
    result = {"judge_model": cfg.step_model("judge"), "per_story": {}}
    try:
        for st in stories:
            if st not in agent:
                continue
            story = read_one(kcfg.path("stories"), st, knowledge_root=kroot)
            verdicts = judge_story_quality(story, agent[st], kn, client)
            result["per_story"][st] = {**summarize(verdicts), "verdicts": verdicts}
    finally:
        tr.close()
    allv = [v for s in result["per_story"].values() for v in s["verdicts"]]
    result.update({k: v for k, v in summarize(allv).items()})
    (run_dir / "quality.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result
