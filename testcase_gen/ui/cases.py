"""Rules for saving edited test cases: what can be edited, defaults for new cases, IDs, problems and notes."""
from __future__ import annotations

import copy
import re
from collections import Counter

from testcase_gen.agent import check_rules, schemas
from testcase_gen.agent.rules import all_labels
from testcase_gen.agent.write_cases import load_registry, save_registry

EDITABLE = ("summary", "priority", "steps", "covers")
ID_RE = re.compile(r"-TC(\d+)$")


def _num(cid: str) -> int:
    m = ID_RE.search(cid or "")
    return int(m.group(1)) if m else 0


def next_case_id(key: str, cases: list[dict], registry: dict) -> str:
    n = max([_num(c["id"]) for c in cases] + [int(registry.get(key, 0))]) + 1
    registry[key] = n
    return f"{key}-TC{n:02d}"


def _common(cases, field, default):
    vals = [c.get(field) for c in cases if c.get(field)]
    return Counter(vals).most_common(1)[0][0] if vals else default


def defaults_for_new(key: str, cid: str, cases: list[dict], story: dict | None, settings: dict) -> dict:
    page = ((story or {}).get("page_labels") or [None])[0] or _common([{"p": (c.get("labels") or [None])[0]}
                                                                         for c in cases], "p", None)
    page = page or (settings.get("page_labels") or ["functional"])[0]
    return {"id": cid, "summary": "", "description": "", "priority": "Medium",
            "labels": [page, "functional"], "status": "New", "owner": "",
            "category": _common(cases, "category", (settings.get("categories") or ["Functional"])[0]),
            "estimated_minutes": 1,
            "module": _common(cases, "module", (settings.get("modules") or [""])[0]),
            "requirement_id": key, "covers": [], "ui_test_types": ["Functional (UI behaviour)"],
            "steps": [{"step_no": 1, "step_description": "", "input_data": "", "expected_outcome": ""}]}


def _clean_steps(steps) -> list[dict]:
    out = []
    for i, s in enumerate(steps or [], 1):
        s = dict(s or {})
        out.append({**{k: v for k, v in s.items() if k not in ("step_no",)},
                    "step_no": i,
                    "step_description": str(s.get("step_description") or "").strip(),
                    "input_data": str(s.get("input_data") or "").strip(),
                    "expected_outcome": str(s.get("expected_outcome") or "").strip()})
    return out


def merge(key: str, saved: list[dict], incoming: list[dict], deleted: list[str], *, story: dict | None,
          settings: dict, kn_root, store=None) -> tuple[list[dict], list[str]]:
    """Saved cases + edits -> new case list (incoming order). Returns (cases, ids actually deleted).

    Only EDITABLE fields come from the client. A case the server doesn't know gets a new ID and defaults."""
    by_id = {c["id"]: c for c in saved}
    registry = load_registry(kn_root, store=store)
    reg_before = dict(registry)
    out, seen = [], set()
    for inc in incoming:
        cid = inc.get("id")
        if cid in by_id and cid not in seen:
            c = copy.deepcopy(by_id[cid])
        else:
            cid = next_case_id(key, list(by_id.values()) + out, registry)
            c = defaults_for_new(key, cid, saved, story, settings)
        for f in EDITABLE:
            if f in inc:
                c[f] = copy.deepcopy(inc[f])
        c["summary"] = str(c.get("summary") or "").strip()
        c["steps"] = _clean_steps(c.get("steps"))
        c["covers"] = [str(a) for a in (c.get("covers") or [])]
        if cid not in by_id:
            c["description"] = f"Test ID: {cid}\nGoal: {c['summary']}"
        if cid not in by_id or len(c["steps"]) != len(by_id[cid].get("steps") or []):
            c["estimated_minutes"] = check_rules.estimate_minutes(c)
        seen.add(cid)
        out.append(c)
    gone = [cid for cid in by_id if cid not in seen and cid in set(deleted or [])]
    missing = [cid for cid in by_id if cid not in seen and cid not in set(deleted or [])]
    if missing:   # a case the client forgot to send is kept, never dropped silently
        out += [by_id[cid] for cid in missing]
    if registry != reg_before:
        save_registry(kn_root, registry, store=store)
    return out, gone


def problems(cases: list[dict], settings: dict) -> list[dict]:
    """Blocking problems: save is refused with 422 when any exist."""
    out = []

    def add(cid, path, msg):
        out.append({"case": cid, "path": path, "message": msg})

    known = all_labels(settings)
    for c in cases:
        cid = c.get("id")
        if not c.get("summary"):
            add(cid, "summary", "Summary is empty.")
        if not c.get("steps"):
            add(cid, "steps", "A test case needs at least one step.")
        for i, s in enumerate(c.get("steps") or []):
            if not s.get("step_description"):
                add(cid, f"steps[{i}].step_description", f"Step {i + 1} has no action.")
            if not s.get("expected_outcome"):
                add(cid, f"steps[{i}].expected_outcome", f"Step {i + 1} has no expected result.")
        if settings.get("priorities") and c.get("priority") not in settings["priorities"]:
            add(cid, "priority", f"Priority '{c.get('priority')}' is not allowed.")
        bad = [l for l in c.get("labels") or [] if known and l not in known]
        if bad:
            add(cid, "labels", f"Labels not in the QMetry settings: {', '.join(bad)}.")
        if settings.get("categories") and c.get("category") not in settings["categories"]:
            add(cid, "category", f"Category '{c.get('category')}' is not in the QMetry settings.")
        if settings.get("modules") and c.get("module") not in settings["modules"]:
            add(cid, "module", f"Module '{c.get('module')}' is not in the QMetry settings.")
        if not out or out[-1]["case"] != cid:
            for e in schemas.validate("test_case", c)[:3]:
                add(cid, "", e)
    return out


def notes(cases: list[dict], acs: dict, plan: dict | None, settings: dict) -> list[dict]:
    """Non-blocking: rule-checker issues and ACs that no case covers."""
    out = [{"case": i.case, "kind": i.kind, "detail": i.detail}
           for i in check_rules.check(cases, acs, plan, settings) if i.kind != "qmetry"]
    out += [{"case": c["id"], "kind": "coverage", "detail": "This case does not list an acceptance criterion."}
            for c in cases if not c.get("covers")]
    covered = {a for c in cases for a in c.get("covers") or []}
    for ac in acs:
        if ac not in covered and not any(n["kind"] == "coverage" and ac in n["detail"] for n in out):
            out.append({"case": None, "kind": "coverage", "detail": f"{ac} is not covered by any case."})
    return out
