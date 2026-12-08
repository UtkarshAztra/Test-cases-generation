"""Step 6: rule checker (code) + reviewer (LLM-as-judge), max `review.max_rounds` rounds."""
from __future__ import annotations

from testcase_gen.agent import rules
from testcase_gen.agent.check_rules import check
from testcase_gen.agent.llm import render
from testcase_gen.agent.write_cases import StoryCtx, fix

CASE_FIELDS = ("id", "summary", "description", "priority", "labels", "category", "covers", "ui_test_types", "steps")


def _issue_dict(i) -> dict:
    if isinstance(i, dict):
        return i
    return {"kind": i.kind, "case": i.case, "detail": i.detail}


def review(cases: list[dict], acs: dict, plan: dict, rule_issues: list, client, story_key: str,
           kn, *, round_no: int = 1, log=None) -> dict:
    ids = {c["id"] for c in cases}
    ctx = {"quality_rules": kn.playbook("quality_rules"), "priority_rules": kn.playbook("priority_rules"),
           "in_scope": rules.FLAGGED_UI_TYPES, "story_key": story_key, "acs": acs,
           "ui_types": plan.get("ui_types", []), "rule_issues": [_issue_dict(i) for i in rule_issues],
           "cases": [{k: c.get(k) for k in CASE_FIELDS} for c in cases]}
    out = client.complete_json("reviewer", render("review", ctx), "review_result")
    note = log or (lambda *a: None)
    flags = []
    for f in out.get("flags", []):
        t = rules.normalise_ui_type(f.get("type", ""))
        if t not in rules.FLAGGED_UI_TYPES:
            note("dropped_flag", {"reason": "out-of-scope type", **f})
            continue
        if f.get("case") and f["case"] not in ids:
            f["case"] = f"{story_key}-{f['case']}" if f"{story_key}-{f['case']}" in ids else None
        flags.append(dict(f, type=t))
    qis = []
    for q in out.get("quality_issues", []):
        cid = q.get("case", "")
        cid = cid if cid in ids else (f"{story_key}-{cid}" if f"{story_key}-{cid}" in ids else None)
        if not cid:
            note("dropped_quality_issue", {"reason": "unknown case", **q})
            continue
        qis.append(dict(q, case=cid))
    out["flags"], out["quality_issues"] = flags, qis
    out["story"], out["round"] = story_key, round_no
    out["rule_issues"] = [_issue_dict(i) for i in rule_issues]
    return out


def findings_for_fix(rule_issues: list, rev: dict, case_ids: set[str]) -> list[dict]:
    fs = []
    for i in rule_issues:
        d = _issue_dict(i)
        fs.append({"case": d["case"] if d["case"] in case_ids else None, "kind": d["kind"], "detail": d["detail"]})
    for f in rev.get("flags", []):
        fs.append({"case": f.get("case"), "kind": f"missing {f['type']}", "detail": f["reason"], "fix": f["fix"]})
    for q in rev.get("quality_issues", []):
        fs.append({"case": q["case"], "kind": "quality", "detail": f"{q['rule']}: {q['detail']}", "fix": q.get("fix", "")})
    return fs


def review_loop(cases: list[dict], ctx: StoryCtx, client, max_rounds: int = 2, *, log=None, save=None):
    """Returns (cases, final_review, rounds, final_rule_issues, open_flags).

    save(name, obj), when given, is called with each round's result and the fixed cases as soon as
    they exist, so they are on disk even if the run stops.
    """
    save = save or (lambda *a: None)
    rounds = []
    rnd = 1
    issues = check(cases, ctx.acs, ctx.plan, ctx.settings, ui_map=ctx.ui_map)
    rev = review(cases, ctx.acs, ctx.plan, issues, client, ctx.key, ctx.kn, round_no=rnd, log=log)
    rounds.append({"round": rnd, "rule_issues": [_issue_dict(i) for i in issues], "flags": rev["flags"],
                   "quality_issues": rev["quality_issues"]})
    save(f"review-round-{rnd}", rounds[-1])
    while (issues or rev["flags"] or rev["quality_issues"]) and rnd < max_rounds:
        cases = fix(cases, findings_for_fix(issues, rev, {c["id"] for c in cases}), ctx, client)
        rnd += 1
        save(f"cases-fixed-round-{rnd}", cases)
        issues = check(cases, ctx.acs, ctx.plan, ctx.settings, ui_map=ctx.ui_map)
        rev = review(cases, ctx.acs, ctx.plan, issues, client, ctx.key, ctx.kn, round_no=rnd, log=log)
        rounds.append({"round": rnd, "rule_issues": [_issue_dict(i) for i in issues], "flags": rev["flags"],
                       "quality_issues": rev["quality_issues"]})
        save(f"review-round-{rnd}", rounds[-1])
    open_flags = []
    for i in issues:
        d = _issue_dict(i)
        open_flags.append({"flag": f"Rule issue: {d['kind']}", "detail": f"{d['case']}: {d['detail']}",
                           "action": "Testing Lead to fix the case by hand or decide it."})
    for f in rev["flags"]:
        open_flags.append({"flag": f"Missing {f['type']}", "detail": f["reason"], "action": f["fix"]})
    for q in rev["quality_issues"]:
        open_flags.append({"flag": f"Quality: {q['rule']}", "detail": f"{q['case']}: {q['detail']}",
                           "action": q.get("fix") or "Fix the case."})
    rev["open_flags"] = open_flags
    return cases, rev, rounds, issues, open_flags
