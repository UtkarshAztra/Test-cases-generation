"""T30 experiments E1-E5 (spec 06 section 5). Non-gating; each writes out/eval/exp-<id>.md.

E1 single-prompt baseline (story + page doc + playbook -> cases, no checks/review)
E2 reviewer model = writer model      E3 examples 0 / 2 / 3
E4 writer batch 5 / 10 / 50           E5 without the 15 team decisions
Usage: python -m testcase_gen.eval.experiments --exp E1 [--variant ...]
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import date
from pathlib import Path

from testcase_gen.agent.config import load_config
from testcase_gen.agent.knowledge import Knowledge
from testcase_gen.agent.llm import get_client, render
from testcase_gen.agent.read_story import read_one
from testcase_gen.agent.result import StoryResult
from testcase_gen.agent.trace import Trace, new_run_id
from testcase_gen.agent.write_cases import assign_ids, finalize
from testcase_gen.eval.compare_gold import (GATE, fresh_knowledge, generate_run, load_gold, score_run)

REPO = Path(__file__).resolve().parents[2]
GOLD = REPO / "My_docs" / "testcase-gen-agent" / "test-cases"

VARIANTS = {
    "E2": {"same-model": {"llm": {"steps": {"reviewer": {"model": None}}}}},
    "E3": {f"examples-{n}": {"generation": {"examples_per_case": n}} for n in (0, 2, 3)},
    "E4": {f"batch-{n}": {"generation": {"writer_batch_size": n}} for n in (5, 10, 50)},
}


def single_prompt_run(cfg, run_dir: Path) -> None:
    """E1 baseline: one call per story, no page model / plan / checks / review."""
    from testcase_gen.agent.export import write_json
    from testcase_gen.agent import rules
    kroot = fresh_knowledge(cfg, run_dir.parent / f"{run_dir.name}-knowledge")
    kn = Knowledge(kroot)
    settings = rules.load_settings()
    for key in ("AUR-201", "AUR-202", "AUR-203", "AUR-204", "AUR-205"):
        story = read_one(cfg.path("stories"), key, knowledge_root=kroot)
        tr = Trace(new_run_id(), run_dir / key / "trace" / "t.jsonl")
        c = get_client(cfg, tr)
        c.start_story(key, tr)
        msgs = render("single_prompt_baseline", {"story": story, "page_doc": kn.page_doc(story["page_labels"][0]).text,
                                                 "playbook": kn.playbook("ui_test_types") + kn.playbook("quality_rules"),
                                                 "decisions": kn.decisions(story=key)})
        out = c.complete_json("write", msgs, "writer_output")
        cases = [finalize(x, story, settings) for x in out["test_cases"]]
        cases, _ = assign_ids(cases, [], {}, key)
        cases = [finalize(x, story, settings) for x in cases]
        tr.close()
        write_json(StoryResult(story=story, cases=cases, acs={a["id"]: a["text"] for a in story["acceptance_criteria"]}),
                   run_dir / key)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", required=True, choices=["E1", "E2", "E3", "E4", "E5"])
    a = ap.parse_args(argv)
    base = load_config()
    gold = load_gold(GOLD)
    out = base.out_dir / "eval" / f"exp-{a.exp}"
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    if a.exp == "E1":
        d = out / "single-prompt"
        if d.exists():
            shutil.rmtree(d)
        single_prompt_run(base, d)
        rows.append(("single-prompt", score_run(base, d, gold)))
    elif a.exp == "E5":
        d = out / "no-decisions"
        kroot = fresh_knowledge(base, out / "no-decisions-kn-src")
        (kroot / "decisions" / "decisions.json").write_text("[]", encoding="utf-8")
        generate_run(base.with_paths(knowledge=kroot), d)
        rows.append(("no-decisions", score_run(base, d, gold)))
    else:
        for name, over in VARIANTS[a.exp].items():
            cfg = base.with_overrides(over)
            d = out / name
            generate_run(cfg, d)
            rows.append((name, score_run(cfg, d, gold)))
    base_p = Path(__file__).resolve().parent / "baseline.json"
    ref = json.loads(base_p.read_text(encoding="utf-8"))["median_overall"] if base_p.exists() else None
    lines = [f"# Experiment {a.exp} ({date.today().isoformat()})", "",
             f"Pipeline baseline (median): {ref:.1%}" if ref is not None else "Pipeline baseline: not recorded yet", "",
             "| Variant | Match | Per story |", "|---|---|---|"]
    for name, s in rows:
        lines.append(f"| {name} | {s['matched']}/{s['gold']} ({s['overall']:.1%}) | " +
                     ", ".join(f"{k} {v['matched']}/{v['gold']}" for k, v in sorted(s["per_story"].items())) + " |")
    (out.parent / f"exp-{a.exp}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
