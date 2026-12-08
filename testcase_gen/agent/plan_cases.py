"""Step 4: planner (LLM) + plan check (code)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from testcase_gen.agent import rules
from testcase_gen.agent.knowledge import Knowledge
from testcase_gen.agent.llm import render

GOLD_DIR = Path(__file__).resolve().parents[1] / "eval" / "gold"


def slug(text: str, n: int = 40) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:n].strip("-")


def check_plan(plan: dict, acs: dict | list, settings: dict) -> list[str]:
    errs = []
    ac_ids = list(acs) if isinstance(acs, dict) else [a["id"] for a in acs]
    types = [rules.normalise_ui_type(t["type"]) for t in plan.get("ui_types", [])]
    for t in rules.FLAGGED_UI_TYPES:
        if types.count(t) != 1:
            errs.append(f"UI type {t!r} must appear exactly once in ui_types (found {types.count(t)})")
    for t in types:
        if t not in rules.FLAGGED_UI_TYPES:
            errs.append(f"unknown or out-of-scope UI type in ui_types: {t!r}")
    by_type = {rules.normalise_ui_type(t["type"]): t for t in plan.get("ui_types", [])}
    for t in rules.ALWAYS_APPLY:
        e = by_type.get(t)
        if e and not e["applies"] and not str(e.get("why", "")).startswith("Covered by"):
            errs.append(f"{t} must apply (or say 'Covered by ...')")
    covered = set()
    known_labels = rules.all_labels(settings)
    for i, o in enumerate(plan.get("outline", []), 1):
        covered |= set(o.get("covers", []))
        for t in o.get("ui_types", []):
            if rules.normalise_ui_type(t) not in rules.FLAGGED_UI_TYPES:
                errs.append(f"outline item {i} ({o.get('title', '')[:40]!r}): unknown UI type {t!r}")
        bad = [lab for lab in o.get("labels", []) if lab not in known_labels]
        if bad:
            errs.append(f"outline item {i}: labels not in QMetry settings: {bad}")
        if o.get("labels") and o["labels"][0] not in settings["page_labels"]:
            errs.append(f"outline item {i}: first label must be a page label {settings['page_labels']}")
        unknown = set(o.get("covers", [])) - set(ac_ids)
        if unknown:
            errs.append(f"outline item {i}: covers unknown ACs {sorted(unknown)}")
    for a in ac_ids:
        if a not in covered:
            errs.append(f"acceptance criterion {a} is not covered by any outline item")
    for t, e in by_type.items():
        if t in rules.FLAGGED_UI_TYPES and e["applies"] and not str(e.get("why", "")).startswith("Covered by"):
            if not any(rules.normalise_ui_type(x) == t for o in plan.get("outline", []) for x in o.get("ui_types", [])):
                errs.append(f"UI type {t!r} applies but no outline item is tagged with it")
    return errs


def _example(story_key: str) -> list:
    gold = json.loads((GOLD_DIR / "ui_types.json").read_text(encoding="utf-8"))
    ex = "AUR-204" if story_key != "AUR-204" else "AUR-202"
    return gold.get(ex, [])


def plan(model: dict, ui_map: dict, story: dict, kn: Knowledge, client, settings: dict) -> dict:
    label = story["page_labels"][0]
    acs = {a["id"]: a["text"] for a in story["acceptance_criteria"]}
    ctx = {
        "ui_types_doc": kn.playbook("ui_test_types"), "field_patterns": kn.playbook("field_patterns"),
        "page_patterns": kn.playbook("page_patterns"), "priority_rules": kn.playbook("priority_rules"),
        "flagged_types": rules.FLAGGED_UI_TYPES, "page_label": label,
        "type_labels": settings["type_labels"], "run_labels": settings["run_labels"],
        "example": _example(story["key"]), "story_key": story["key"], "story": story, "page_model": model,
        "assumptions": ui_map.get("assumptions", []), "questions": ui_map.get("questions", []),
        "decisions": kn.decisions(story=story["key"]),
    }
    out = client.complete_json("plan", render("plan", ctx), "plan",
                               extra_check=lambda p: check_plan(p, acs, settings))
    for t in out["ui_types"]:
        t["type"] = rules.normalise_ui_type(t["type"])
    seen = set()
    for o in out["outline"]:
        o["ui_types"] = [rules.normalise_ui_type(t) for t in o["ui_types"]]
        k = base = slug(o["title"]) or "case"
        n = 2
        while k in seen:
            k, n = f"{base}-{n}", n + 1
        seen.add(k)
        o["key"] = k
    return out
