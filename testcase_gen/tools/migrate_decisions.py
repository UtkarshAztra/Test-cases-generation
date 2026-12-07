"""Migrate the 15 Phase 0 decisions into one numbered file (D-001...D-015).

build.py DECISIONS 1-11  -> D-001..D-011  (legacy_ref "build.py #n")
assumptions.md 1-4       -> D-012..D-015  (legacy_ref "assumptions.md #n")
Also writes questions.json ([]) and id_registry.json (highest TC number ever used).
Usage: python -m testcase_gen.tools.migrate_decisions
"""
from __future__ import annotations

import importlib
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "My_docs" / "testcase-gen-agent" / "scripts"
ASSUMPTIONS = REPO / "My_docs" / "assumptions.md"
GOLD = REPO / "My_docs" / "testcase-gen-agent" / "test-cases"
OUT = REPO / "testcase_gen" / "knowledge" / "decisions"

PAGE_OF = {"AUR-201": "login", "AUR-202": "supply-protection", "AUR-203": "supply-protection",
           "AUR-204": "supply-protection", "AUR-205": "supply-protection"}

# cases affected for the assumptions.md decisions (design section 8 table)
ASSUMPTION_CASES = {
    1: {"stories": ["AUR-201"], "cases_affected": {"removed": ["AUR-201-TC30"], "changed": [],
                                                   "labelled": {"run-last": ["AUR-201-TC29"]}}},
    2: {"stories": ["AUR-201"], "cases_affected": {"removed": [], "changed": ["AUR-201-TC18", "AUR-201-TC20"],
                                                   "labelled": {"known-defect": ["AUR-201-TC18", "AUR-201-TC20"]}}},
    3: {"stories": ["AUR-203", "AUR-204"], "cases_affected": {
        "removed": ["AUR-203-TC11"], "changed": [],
        "labelled": {"blocked": ["AUR-203-TC09", "AUR-203-TC12", "AUR-204-TC02"]}}},
    4: {"stories": ["AUR-204"], "cases_affected": {"removed": [], "changed": ["AUR-204-TC17"],
                                                   "labelled": {"needs-confirmation": ["AUR-204-TC17"]}}},
}


def _iso(date_text: str) -> str:
    months = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep",
                                          "Oct", "Nov", "Dec"], 1)}
    m = re.match(r"(\d{1,2}) (\w{3}) (\d{4})", date_text.strip())
    return f"{m.group(3)}-{months[m.group(2)]:02d}-{int(m.group(1)):02d}" if m else date_text.strip()


def _field(block: str, name: str) -> str:
    """Text of '- **Name:** ...' including indented sub-bullets, until the next top-level bullet."""
    m = re.search(rf"^- \*\*{re.escape(name)}:\*\*(.*?)(?=^- \*\*|\Z)", block, re.S | re.M)
    if not m:
        return ""
    lines = [ln.strip().lstrip("-").strip() for ln in m.group(1).strip().splitlines()]
    return " ".join(x for x in lines if x)


def parse_assumptions(text: str) -> list[dict]:
    out = []
    for m in re.finditer(r"^## Decision (\d+): (.+?)$(.*?)(?=^## |\Z)", text, re.S | re.M):
        n, title, block = int(m.group(1)), m.group(2).strip(), m.group(3)
        out.append({"n": n, "title": title, "date": _iso(_field(block, "Date")),
                    "decided": _field(block, "Decided"), "why": _field(block, "Why"),
                    "would_change_it": _field(block, "What would change it") or None})
    return out


def build_decisions() -> list[dict]:
    sys.path.insert(0, str(SCRIPTS))
    try:
        build = importlib.import_module("build")
    finally:
        sys.path.pop(0)
    stories_of: dict[int, list[str]] = {}
    for story, nums in build.DECISIONS.items():
        for n in nums:
            stories_of.setdefault(n, []).append(story)
    decisions = []
    for n in sorted(build.DECISION_TEXT):
        stories = sorted(stories_of.get(n, []))
        decisions.append({
            "id": f"D-{n:03d}", "date": "2026-12-02", "question": None,
            "decided": build.DECISION_TEXT[n], "why": "Phase 0 team decision (rounds 1-2), recorded in build.py.",
            "stories": stories, "pages": sorted({PAGE_OF[s] for s in stories}),
            "cases_affected": {"removed": [], "changed": [], "labelled": {}},
            "would_change_it": None, "legacy_ref": f"build.py #{n}"})
    for a in parse_assumptions(ASSUMPTIONS.read_text(encoding="utf-8")):
        extra = ASSUMPTION_CASES[a["n"]]
        decisions.append({
            "id": f"D-{11 + a['n']:03d}", "date": a["date"], "question": None,
            "decided": f"{a['title']}. {a['decided']}", "why": a["why"],
            "stories": extra["stories"], "pages": sorted({PAGE_OF[s] for s in extra["stories"]}),
            "cases_affected": extra["cases_affected"], "would_change_it": a["would_change_it"],
            "legacy_ref": f"assumptions.md #{a['n']}"})
    return decisions


def render_md(decisions: list[dict]) -> str:
    lines = ["# Team decisions", "", "Generated from decisions.json. Do not edit by hand; use `testcase-gen decide`.", ""]
    for d in decisions:
        lines += [f"## {d['id']}" + (f" ({d['legacy_ref']})" if d.get("legacy_ref") else ""), "",
                  f"- **Date:** {d['date']}", f"- **Stories:** {', '.join(d['stories'])}",
                  f"- **Decided:** {d['decided']}", f"- **Why:** {d['why']}"]
        ca = d.get("cases_affected") or {}
        if ca.get("removed"):
            lines.append(f"- **Removed:** {', '.join(ca['removed'])}")
        if ca.get("changed"):
            lines.append(f"- **Changed:** {', '.join(ca['changed'])}")
        for lab, ids in (ca.get("labelled") or {}).items():
            lines.append(f"- **Labelled {lab}:** {', '.join(ids)}")
        if d.get("question"):
            lines.append(f"- **Question:** {d['question']}")
        if d.get("would_change_it"):
            lines.append(f"- **What would change it:** {d['would_change_it']}")
        lines.append("")
    return "\n".join(lines)


def id_registry() -> dict[str, int]:
    reg: dict[str, int] = {}
    for f in sorted(GOLD.glob("AUR-*-testcases.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        nums = [int(c["id"].rsplit("TC", 1)[1]) for c in d["test_cases"]]
        reg[d["story"]] = max(nums)
    # removed IDs count as used
    for cid in ("AUR-201-TC30", "AUR-203-TC11"):
        story, n = cid.rsplit("-TC", 1)
        reg[story] = max(reg.get(story, 0), int(n))
    return reg


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    decisions = build_decisions()
    (OUT / "decisions.json").write_text(json.dumps(decisions, indent=2, ensure_ascii=False), encoding="utf-8")
    (OUT / "decisions.md").write_text(render_md(decisions), encoding="utf-8")
    if not (OUT / "questions.json").exists():
        (OUT / "questions.json").write_text("[]\n", encoding="utf-8")
    (OUT / "id_registry.json").write_text(json.dumps(id_registry(), indent=2), encoding="utf-8")
    print(f"{len(decisions)} decisions written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
