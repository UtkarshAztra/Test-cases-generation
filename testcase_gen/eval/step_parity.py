"""T26: compare intermediate steps (page model, UI-type plan) with Phase 0.

Scores the page models / plans stored in out/<story>/<story>-testcases.json (no new LLM calls).
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from testcase_gen.agent import rules
from testcase_gen.agent.page_model import norm

LIMITS = ("min", "max", "max_length", "whole_number", "required")


def _key(name: str) -> str:
    return norm(name).strip(" \"'").replace("(n)", "").strip()


def compare_page_model(agent: dict, gold: dict) -> dict:
    af = {_key(f["name"]): f for f in agent.get("fields", [])}
    gf = {_key(f["name"]): f for f in gold.get("fields", [])}
    limit_mismatch = []
    for k in sorted(set(af) & set(gf)):
        for lim in LIMITS:
            g, a = gf[k].get(lim), af[k].get(lim)
            if g is not None and a != g:
                limit_mismatch.append({"field": gf[k]["name"], "limit": lim, "gold": g, "agent": a})
    am = [norm(m["text"] if isinstance(m, dict) else m) for m in agent.get("messages", [])]
    gm = [norm(m["text"] if isinstance(m, dict) else m) for m in gold.get("messages", [])]
    # a gold message is matched when it is contained in (or contains) an agent message
    matched = [g for g in gm if any(g in a or a in g for a in am if a)]
    missing_msgs = [g for g in gm if g not in matched]
    n_f = len(gf) or 1
    n_m = len(gm) or 1
    return {
        "fields_matched": sorted(set(af) & set(gf)), "fields_missing": sorted(set(gf) - set(af)),
        "fields_extra": sorted(set(af) - set(gf)), "limit_mismatch": limit_mismatch,
        "messages_matched": len(matched), "messages_missing": missing_msgs, "messages_gold": len(gm),
        "field_recall": (len(set(af) & set(gf)) / n_f) if gf else 1.0,
        "message_recall": (len(matched) / n_m) if gm else 1.0,
        "warnings": agent.get("warnings", []),
    }


def compare_plan(agent: list | dict, gold: list) -> dict:
    a_types = agent["ui_types"] if isinstance(agent, dict) else agent
    a = {rules.normalise_ui_type(t["type"]): t for t in a_types}
    g = {rules.normalise_ui_type(t["type"]): t for t in gold}
    agree, mismatch = 0, []
    for t in rules.FLAGGED_UI_TYPES:
        if t not in g:
            continue
        if t in a and bool(a[t]["applies"]) == bool(g[t]["applies"]):
            agree += 1
        else:
            mismatch.append({"type": t, "gold": g[t]["applies"], "gold_why": g[t]["why"],
                             "agent": a.get(t, {}).get("applies"), "agent_why": a.get(t, {}).get("why")})
    return {"agree": agree, "of": sum(1 for t in rules.FLAGGED_UI_TYPES if t in g), "mismatch": mismatch}


def _load_outputs(out_dir: Path) -> dict[str, dict]:
    return {p.parent.name: json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(Path(out_dir).glob("*/*-testcases.json"))}


def run_step_parity(args, cfg) -> int:
    gold_dir = Path(args.gold)
    outputs = _load_outputs(cfg.out_dir)
    if not outputs:
        print(f"no agent outputs in {cfg.out_dir}; run `testcase-gen generate --all` first")
        return 2
    lines = [f"# Step parity: {args.step} ({date.today().isoformat()})", ""]
    report, ok = {}, True
    if args.step == "page_model":
        gold = json.loads((gold_dir / "page_models.json").read_text(encoding="utf-8"))
        lines += ["| Story | Fields matched | Missing | Extra | Limit mismatches | Messages matched | Warnings |",
                  "|---|---|---|---|---|---|---|"]
        for st in sorted(gold):
            if st not in outputs:
                continue
            r = compare_page_model(outputs[st]["page_model"], gold[st])
            report[st] = r
            ok &= not r["fields_missing"] and not r["limit_mismatch"] and not r["messages_missing"]
            lines.append(f"| {st} | {len(r['fields_matched'])}/{len(r['fields_matched']) + len(r['fields_missing'])} | "
                         f"{', '.join(r['fields_missing']) or '-'} | {', '.join(r['fields_extra']) or '-'} | "
                         f"{len(r['limit_mismatch'])} | {r['messages_matched']}/{r['messages_gold']} | {len(r['warnings'])} |")
        for st, r in report.items():
            if r["limit_mismatch"] or r["messages_missing"]:
                lines += ["", f"## {st}", ""] + [f"- limit {m['field']}.{m['limit']}: gold {m['gold']!r}, agent "
                                                 f"{m['agent']!r}" for m in r["limit_mismatch"]] + \
                         [f"- missing message: {m!r}" for m in r["messages_missing"]]
    else:
        gold = json.loads((gold_dir / "ui_types.json").read_text(encoding="utf-8"))
        lines += ["| Story | Applies/not agreement | Mismatches |", "|---|---|---|"]
        for st in sorted(gold):
            if st not in outputs or not outputs[st].get("ui_type_plan"):
                continue
            r = compare_plan(outputs[st]["ui_type_plan"], gold[st])
            report[st] = r
            ok &= r["agree"] >= r["of"] - 1
            lines.append(f"| {st} | {r['agree']}/{r['of']} | "
                         f"{'; '.join(m['type'] for m in r['mismatch']) or '-'} |")
        for st, r in report.items():
            for m in r["mismatch"]:
                lines.append(f"- {st} {m['type']}: gold {m['gold']} ({m['gold_why']}) / agent {m['agent']} "
                             f"({m['agent_why']})")
    out = Path(cfg.out_dir) / "eval"
    out.mkdir(parents=True, exist_ok=True)
    stem = f"step-parity-{args.step}-{date.today().isoformat()}"
    (out / f"{stem}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / f"{stem}.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n".join(lines))
    print(f"\nwrote {out / stem}.md")
    return 0 if ok else 1
