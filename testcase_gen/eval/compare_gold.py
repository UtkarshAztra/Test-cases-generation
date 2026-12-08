"""T27/T28: gold-set scenario match against the 83 Phase 0 cases.

`compare --gold <dir> [--repeats N]` regenerates all stories into out/eval/run-<i>/ with a fresh
ID registry and no previous cases, judges every gold case against its candidates with an LLM
rubric, and reports the match % per story and overall (gate: median >= 80%).
`--rescore <run dir>` re-judges an existing run without regenerating.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
import shutil
import statistics
import sys
from datetime import date
from pathlib import Path

from testcase_gen.agent import rules
from testcase_gen.agent.llm import get_client, render
from testcase_gen.agent.trace import Trace, new_run_id

REMOVED = {"AUR-201-TC30", "AUR-203-TC11"}
STATUS_LABELS = {"known-defect", "needs-confirmation", "blocked", "not-repeatable", "run-last"}
JUDGE_BATCH = 8
GATE = 0.80
JUDGE_SCHEMA = {"type": "object", "required": ["matches"], "properties": {"matches": {"type": "array", "items": {
    "type": "object", "required": ["gold_id", "match", "candidate_id", "reason"],
    "properties": {"gold_id": {"type": "string"}, "match": {"type": "boolean"},
                   "candidate_id": {"type": ["string", "null"]}, "reason": {"type": "string"}}}}}}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


def _tok(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", (s or "").lower()))


def load_gold(gold_dir: Path) -> dict[str, list[dict]]:
    out = {}
    for p in sorted(Path(gold_dir).glob("AUR-*-testcases.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        out[d["story"]] = d["test_cases"]
    ids = {c["id"] for cs in out.values() for c in cs}
    assert not (ids & REMOVED), "removed cases must not be in the gold set"
    return out


def load_agent(run_dir: Path) -> dict[str, list[dict]]:
    return {p.parent.name: json.loads(p.read_text(encoding="utf-8"))["test_cases"]
            for p in sorted(Path(run_dir).glob("*/*-testcases.json"))}


def candidates(gold_case: dict, agent_cases: list[dict], k: int = 5) -> list[dict]:
    gt = {rules.normalise_ui_type(t) for t in gold_case.get("ui_test_types", [])}
    gc = set(gold_case.get("covers", []))
    scored = []
    for a in agent_cases:
        at = {rules.normalise_ui_type(t) for t in a.get("ui_test_types", [])}
        ac = set(a.get("covers", []))
        cov_ok = (gc & ac) if gc else True
        if not (cov_ok and (gt & at)):
            continue
        sim = len(_tok(gold_case["summary"]) & _tok(a["summary"])) / (len(_tok(gold_case["summary"]) | _tok(a["summary"])) or 1)
        scored.append((-(len(gc & ac) + len(gt & at) + 3 * sim), a["id"], a))
    return [a for _, _, a in sorted(scored, key=lambda x: (x[0], x[1]))[:k]]


def _brief(c: dict) -> dict:
    return {"id": c["id"], "summary": c["summary"], "covers": c.get("covers", []),
            "ui_test_types": c.get("ui_test_types", []),
            "steps": [f"{s['step_no']}. {s['step_description']} | {s.get('input_data', '')} => {s['expected_outcome']}"
                      for s in c.get("steps", [])]}


def judge_story(gold_cases: list[dict], agent_cases: list[dict], client) -> list[dict]:
    """Return one verdict per gold case: {gold_id, match, candidate_id, reason, n_candidates}."""
    verdicts, todo = [], []
    for g in gold_cases:
        cands = candidates(g, agent_cases)
        if not cands:
            verdicts.append({"gold_id": g["id"], "match": False, "candidate_id": None,
                             "reason": "no candidate with overlapping covers and UI types", "n_candidates": 0})
        else:
            todo.append((g, cands))
    for i in range(0, len(todo), JUDGE_BATCH):
        chunk = todo[i:i + JUDGE_BATCH]
        items = [{"gold": _brief(g), "candidates": [_brief(c) for c in cands]} for g, cands in chunk]
        allowed = {g["id"]: {c["id"] for c in cands} for g, cands in chunk}

        def check(o, allowed=allowed):
            errs = []
            got = {m["gold_id"] for m in o["matches"]}
            if got != set(allowed):
                errs.append(f"answer exactly once for each gold id: {sorted(allowed)}")
            for m in o["matches"]:
                if m["match"] and m["candidate_id"] not in allowed.get(m["gold_id"], set()):
                    errs.append(f"{m['gold_id']}: candidate {m['candidate_id']} is not in its candidate list")
            return errs
        out = client.complete_json("judge", render("judge", {"items": items}), JUDGE_SCHEMA, extra_check=check)
        n = {g["id"]: len(c) for g, c in chunk}
        for m in out["matches"]:
            verdicts.append({**m, "n_candidates": n[m["gold_id"]]})
    order = {g["id"]: i for i, g in enumerate(gold_cases)}
    return sorted(verdicts, key=lambda v: order[v["gold_id"]])


def assign_one_to_one(verdicts: list[dict]) -> list[dict]:
    used = set()
    for v in verdicts:
        if v["match"] and v["candidate_id"] in used:
            v["match"], v["reason"] = False, f"candidate {v['candidate_id']} already matched an earlier gold case"
            v["candidate_id"] = None
        elif v["match"]:
            used.add(v["candidate_id"])
    return verdicts


def score(gold: dict, agent: dict, verdicts: dict[str, list[dict]]) -> dict:
    per_story, prio_agree, label_agree, pairs = {}, 0, 0, 0
    for st, gcs in gold.items():
        vs = verdicts.get(st, [])
        m = sum(1 for v in vs if v["match"])
        per_story[st] = {"matched": m, "gold": len(gcs), "pct": m / len(gcs) if gcs else 0.0,
                         "agent_cases": len(agent.get(st, []))}
        g_by = {c["id"]: c for c in gcs}
        a_by = {c["id"]: c for c in agent.get(st, [])}
        matched_agent = set()
        for v in vs:
            if v["match"]:
                pairs += 1
                g, a = g_by[v["gold_id"]], a_by[v["candidate_id"]]
                matched_agent.add(a["id"])
                prio_agree += g["priority"] == a["priority"]
                label_agree += (set(g["labels"]) & STATUS_LABELS) == (set(a["labels"]) & STATUS_LABELS)
        per_story[st]["extra_agent_cases"] = sorted(set(a_by) - matched_agent)
    total_m = sum(s["matched"] for s in per_story.values())
    total_g = sum(s["gold"] for s in per_story.values())
    return {"overall": total_m / total_g if total_g else 0.0, "matched": total_m, "gold": total_g,
            "per_story": per_story, "priority_agreement": prio_agree / pairs if pairs else None,
            "status_label_agreement": label_agree / pairs if pairs else None}


KNOWLEDGE_SUFFIXES = {".md", ".json", ".yaml", ".yml", ".txt", ".csv"}


def _knowledge_text(knowledge_dir: Path | None) -> str:
    if not knowledge_dir or not Path(knowledge_dir).is_dir():
        return ""
    return " ".join(_norm(p.read_text(encoding="utf-8", errors="ignore"))
                    for p in sorted(Path(knowledge_dir).rglob("*")) if p.is_file() and p.suffix in KNOWLEDGE_SUFFIXES)


def leakage(run_dir: Path, gold: dict, knowledge_dir: Path | None = None) -> list[str]:
    """Gold summaries (>= 30 chars) found in any prompt sent to the LLM in this run's traces.

    Not counted as leakage:
    - a summary that is also text in the knowledge pack the run used (a legitimate input, e.g. a
      requirement sentence). Defaults to the run's own knowledge copy, `<run>-knowledge/`;
    - a summary the agent itself wrote earlier in the same trace (an LLM response), which later
      prompts (reviewer, fix) echo back. Gold text in a prompt *before* the agent produced it is
      still leakage.
    """
    run_dir = Path(run_dir)
    if knowledge_dir is None:
        knowledge_dir = run_dir.parent / f"{run_dir.name}-knowledge"
    ktext = _knowledge_text(knowledge_dir)
    sums = {s: gid for s, gid in ((_norm(c["summary"]), c["id"]) for cs in gold.values() for c in cs
                                  if len(c["summary"]) >= 30) if s not in ktext}
    hits = set()
    for tf in run_dir.glob("*/trace/*.jsonl"):
        agent_said = ""  # normalised LLM responses seen so far in this trace (chronological file order)
        with open(tf, encoding="utf-8") as fh:  # one line at a time: traces can be large
            for line in fh:
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:  # last line of a run that was stopped mid-write
                    continue
                if rec.get("step") == "judge":
                    continue
                prompt = _norm(" ".join(m.get("content", "") for m in rec.get("messages") or []
                                        if m.get("role") in ("system", "user")))
                for s, gid in sums.items():
                    if s in prompt and s not in agent_said:
                        hits.add(gid)
                agent_said += " " + _norm(rec.get("response") or "")
    return sorted(hits)


def fresh_knowledge(cfg, dest: Path) -> Path:
    """Copy of the knowledge pack with an empty ID registry and no questions (no ID bias)."""
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(cfg.knowledge_dir, dest)
    (dest / "decisions" / "id_registry.json").write_text("{}", encoding="utf-8")
    (dest / "decisions" / "questions.json").write_text("[]", encoding="utf-8")
    return dest


def generate_run(cfg, run_dir: Path) -> None:
    from testcase_gen.agent.pipeline import export_results, generate, story_keys
    if run_dir.exists():
        shutil.rmtree(run_dir)
    kroot = fresh_knowledge(cfg, run_dir.parent / f"{run_dir.name}-knowledge")
    rcfg = cfg.with_paths(knowledge=kroot, out=run_dir)
    results = []
    # with input.source jira the stories come back as KAN keys: generate them under their
    # old AUR keys (jira.key_map / story-key-map.json) so they match the gold set
    from testcase_gen.agent.jira_source import story_key_map
    old = {v: k for k, v in story_key_map(rcfg).items()}
    for key in [old.get(k, k) for k in story_keys(rcfg)]:
        print(f"  generating {key}", flush=True)
        results.append(generate(key, rcfg))
    export_results(results, rcfg)


def score_run(cfg, run_dir: Path, gold: dict) -> dict:
    agent = load_agent(run_dir)
    tr = Trace(new_run_id(), run_dir / "judge-trace.jsonl")
    client = get_client(cfg, tr)
    client.start_story("judge", tr)
    client.cfg = cfg.with_overrides({"llm": {"max_calls_per_story": 200}})
    verdicts = {st: assign_one_to_one(judge_story(gold[st], agent.get(st, []), client)) for st in gold}
    tr.close()
    s = score(gold, agent, verdicts)
    s["leakage"] = leakage(run_dir, gold)
    s["valid"] = not s["leakage"]
    s["run_dir"] = str(run_dir)
    (run_dir / "verdicts.json").write_text(json.dumps(verdicts, indent=2, ensure_ascii=False), encoding="utf-8")
    (run_dir / "score.json").write_text(json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8")
    return s


def spot_check_file(runs: list[dict], out: Path, frac: float = 0.2, seed: int = 7) -> Path:
    rows = []
    for r in runs:
        v = json.loads((Path(r["run_dir"]) / "verdicts.json").read_text(encoding="utf-8"))
        rows += [dict(x, run=Path(r["run_dir"]).name) for st in v.values() for x in st if x["n_candidates"]]
    random.Random(seed).shuffle(rows)
    pick = rows[: max(1, int(len(rows) * frac))] if rows else []
    p = out / "spot_check.csv"
    with p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["run", "gold_id", "candidate_id", "judge_match", "judge_reason", "person_agrees"])
        for x in pick:
            w.writerow([x["run"], x["gold_id"], x["candidate_id"] or "", x["match"], x["reason"], ""])
    return p


def spot_check_disagreement(csv_path: Path) -> float | None:
    rows = list(csv.DictReader(Path(csv_path).open(encoding="utf-8")))
    filled = [r for r in rows if r["person_agrees"].strip()]
    if not filled:
        return None
    return sum(r["person_agrees"].strip().lower() in ("n", "no", "false", "0") for r in filled) / len(filled)


def report(runs: list[dict], out: Path) -> Path:
    med = statistics.median(r["overall"] for r in runs)
    lines = [f"# Gold-set comparison ({date.today().isoformat()})", "",
             f"Runs: {len(runs)} · median overall match **{med:.1%}** (gate {GATE:.0%}) · "
             f"{'PASS' if med >= GATE else 'FAIL'}", "",
             "| Run | Overall | " + " | ".join(sorted(runs[0]["per_story"])) + " | Priority agr. | Status-label agr. | Leakage |",
             "|---|---|" + "---|" * len(runs[0]["per_story"]) + "---|---|---|"]
    for r in runs:
        ps = r["per_story"]
        lines.append(f"| {Path(r['run_dir']).name} | {r['matched']}/{r['gold']} ({r['overall']:.1%}) | " +
                     " | ".join(f"{ps[s]['matched']}/{ps[s]['gold']}" for s in sorted(ps)) +
                     f" | {r['priority_agreement'] or 0:.0%} | {r['status_label_agreement'] or 0:.0%} | "
                     f"{', '.join(r['leakage']) or 'none'} |")
    lines += ["", "Per-story advisory target at 80%: AUR-201 24, AUR-202 9, AUR-203 12, AUR-204 17, AUR-205 6.",
              "Extra agent cases are listed in each run's score.json (not penalised).",
              "Removed gold cases AUR-201-TC30 / AUR-203-TC11 are not in the gold set."]
    p = out / f"gold-{date.today().isoformat()}.md"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / f"gold-{date.today().isoformat()}.json").write_text(
        json.dumps({"median_overall": med, "runs": runs}, indent=2, ensure_ascii=False), encoding="utf-8")
    return p


def run_compare(cfg, gold_dir: Path, repeats: int, rescore: str | None = None) -> tuple[float, list[dict]]:
    gold = load_gold(gold_dir)
    out = Path(cfg.out_dir) / "eval"
    out.mkdir(parents=True, exist_ok=True)
    runs = []
    if rescore:
        dirs = [Path(d) for d in rescore.split(",")]
    else:
        dirs = [out / f"run-{i + 1}" for i in range(repeats)]
        for d in dirs:
            print(f"run {d.name}", flush=True)
            generate_run(cfg, d)
    for d in dirs:
        s = score_run(cfg, d, gold)
        print(f"{d.name}: {s['matched']}/{s['gold']} = {s['overall']:.1%}  leakage={s['leakage'] or 'none'}", flush=True)
        runs.append(s)
    rp = report(runs, out)
    spot_check_file(runs, out)
    print(f"wrote {rp} and {out / 'spot_check.csv'}")
    return statistics.median(r["overall"] for r in runs), runs


def run_compare_cli(args, cfg) -> int:
    med, runs = run_compare(cfg, Path(args.gold), args.repeats, args.rescore)
    if any(not r["valid"] for r in runs):
        print("INVALID: gold text leaked into prompts")
        return 1
    return 0 if med >= GATE else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spot-check", required=True, help="filled spot_check.csv")
    a = ap.parse_args(argv)
    d = spot_check_disagreement(Path(a.spot_check))
    if d is None:
        print("no person verdicts filled in yet")
        return 2
    print(f"person/judge disagreement: {d:.1%} ({'OK' if d <= 0.10 else 'TOO HIGH: fix the judge rubric'})")
    return 0 if d <= 0.10 else 1


if __name__ == "__main__":
    sys.exit(main())
