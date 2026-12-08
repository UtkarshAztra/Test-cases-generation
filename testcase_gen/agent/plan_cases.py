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


def check_conditions(plan: dict, acs: dict | list) -> list[str]:
    """The per-AC condition checklist: every AC lists its conditions, every condition is checked by an
    outline item, and outline items only name conditions from the checklist."""
    errs = []
    ac_ids = list(acs) if isinstance(acs, dict) else [a["id"] for a in acs]
    listed = plan.get("ac_conditions")
    if not listed:
        return ["ac_conditions is missing: list the conditions of every acceptance criterion first"]
    by_ac = {e.get("ac"): e.get("conditions") or [] for e in listed}
    ids: list[str] = []
    for a in ac_ids:
        if not by_ac.get(a):
            errs.append(f"ac_conditions: acceptance criterion {a} has no conditions listed")
        ids += [c.get("id") for c in by_ac.get(a) or []]
    for a in by_ac:
        if a not in ac_ids:
            errs.append(f"ac_conditions: unknown acceptance criterion {a!r}")
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        errs.append(f"ac_conditions: condition ids must be unique, repeated: {dup}")
    used = set()
    for i, o in enumerate(plan.get("outline", []), 1):
        unknown = set(o.get("conditions") or []) - set(ids)
        if unknown:
            errs.append(f"outline item {i}: conditions not in ac_conditions {sorted(unknown)}")
        used |= set(o.get("conditions") or [])
    missing = [i for i in ids if i not in used]
    if missing:
        errs.append(f"conditions not checked by any outline item (add an item for each): {missing}")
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
                               extra_check=lambda p: check_plan(p, acs, settings) + check_conditions(p, acs))
    text = {c["id"]: f"{e['ac']}: {c['text']}" for e in out.get("ac_conditions", []) for c in e["conditions"]}
    for o in out["outline"]:  # the writer sees what each case must prove, not only the ids
        o["checks"] = [text[i] for i in o.get("conditions") or [] if i in text]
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
