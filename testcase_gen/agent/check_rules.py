"""Step 6 rule checker: port of Phase 0 `build.py check()` plus the agent-only checks (spec 03 §3 Step 6).

Port notes (behaviour kept from build.py):
- vague words: whole word, case-insensitive, in step descriptions and expected outcomes only;
- known-defect: label <=> "Known defect" in the description (both directions);
- Approve click: summary contains "Approve" or "approved", a step description has click + "Approve",
  the case is not labelled not-repeatable and the case text has no "greyed out, click it";
  "click" is matched case-insensitively (plan T13), "Approve" case-sensitively as in build.py;
- credentials: build.py's `@aztra` / `password:` rule, generalised to any e-mail whose domain is not a
  reserved example domain (example.com/.org/.net, *.example, *.test, *.invalid);
- page label first: first label must be a page label from QMetry settings (build.py hard-coded the two pages).
"""
from __future__ import annotations

import json
import math
import re
from collections import namedtuple

from .rules import DESCRIPTION_PARTS, QUALITY_BANNED, RUN_LABELS, all_labels, normalise_ui_type

Issue = namedtuple("Issue", "kind case detail")

AGENT_FIELDS = ("description_parts", "saves_data", "irreversible", "wrong_signins", "known_defect_expect",
                "outline_key", "extra_minutes")

_VAGUE = [(w, re.compile(r"\b" + re.escape(w) + r"\b", re.I)) for w in QUALITY_BANNED]
_PASSWORD = re.compile(r"password\s*[:=](?!\s*(TEST|WrongPass|the|\"|\\\"))", re.I)
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")
_SAFE_DOMAINS = re.compile(r"(^|\.)(example\.(com|org|net)|example|test|invalid|localhost)$", re.I)
_CLICK = re.compile(r"click", re.I)
_RESTORE = re.compile(r"\bput (?:\w+ )*back\b|\brestor|original value|\bcleanup\b", re.I)
_SAVE = re.compile(r"\bsave\b", re.I)
_ASSUMPTION_ID = re.compile(r"\bA\d+\b")


def estimate_minutes(case: dict) -> int:
    """Phase 0 rule (common.tc): ceil(number of steps * 1 minute + extra waiting minutes)."""
    return math.ceil(len(case.get("steps") or []) * 1 + (case.get("extra_minutes") or 0))


def _is_agent_case(c: dict) -> bool:
    return any(k in c for k in AGENT_FIELDS)


def _ui_types(c: dict) -> list[str]:
    return [normalise_ui_type(t) for t in (c.get("ui_test_types") or c.get("ui_types") or [])]


def _plan_rows(plan: dict | list | None):
    rows = plan.get("ui_types", []) if isinstance(plan, dict) else (plan or [])
    for r in rows:
        if isinstance(r, dict):
            yield r.get("type", ""), bool(r.get("applies")), r.get("why") or ""
        else:
            t, applies, why = r
            yield t, bool(applies), why or ""


def _credentials(txt: str) -> bool:
    if re.search(r"@aztra", txt, re.I) or _PASSWORD.search(txt):
        return True
    return any(not _SAFE_DOMAINS.search(m.group(1)) for m in _EMAIL.finditer(txt))


def check(cases: list[dict], acs: dict[str, str], plan: dict | None, settings: dict | None, *,
          ui_map: dict | None = None) -> list[Issue]:
    issues: list[Issue] = []
    add = lambda *a: issues.append(Issue(*a))  # noqa: E731
    settings = settings or {}
    page_labels = settings.get("page_labels") or ["login", "supply-protection"]

    ac_ids = set(acs)
    covered = {a for c in cases for a in c.get("covers", [])}
    for a in sorted(ac_ids - covered):
        add("coverage", a, "no case covers this acceptance criterion")
    for a in sorted(covered - ac_ids):
        add("coverage", a, "case cites an unknown AC")
    ids = [c["id"] for c in cases]
    if len(ids) != len(set(ids)):
        add("ids", "-", "duplicate case ids")

    for c in cases:
        cid = c["id"]
        txt = json.dumps(c, ensure_ascii=False)
        desc = c.get("description", "")
        labels = c.get("labels") or []
        steps = c.get("steps") or []
        for w, rx in _VAGUE:
            for s in steps:
                for f in ("step_description", "expected_outcome"):
                    if rx.search(s.get(f) or ""):
                        add("vague word", cid, f"step {s['step_no']} {f}: '{w}'")
        for s in steps:
            if not (s.get("expected_outcome") or "").strip() or not (s.get("step_description") or "").strip():
                add("empty step", cid, f"step {s['step_no']}")
        for part in DESCRIPTION_PARTS:
            if part not in desc:
                add("description", cid, f"missing {part}")
        if not labels or labels[0] not in page_labels:
            add("labels", cid, "first label is not the page label")
        kd = "known-defect" in labels
        if kd != (RUN_LABELS["known-defect"] in desc):
            add("known-defect", cid, "label and note do not match")
        nr = "not-repeatable" in labels
        if nr and RUN_LABELS["not-repeatable"] not in desc:
            add("not-repeatable", cid, "missing fresh-data precondition")
        summary = c.get("summary", "")
        if ("Approve" in summary or "approved" in summary) \
                and any(_CLICK.search(s["step_description"]) and "Approve" in s["step_description"] for s in steps) \
                and not nr and "greyed out, click it" not in txt:
            add("not-repeatable", cid, "clicks Approve but not labelled not-repeatable")
        if "blocked" in labels and RUN_LABELS["blocked"] not in desc:
            add("blocked", cid, "missing 'can run only when' precondition")
        if "needs-confirmation" in labels and RUN_LABELS["needs-confirmation"] not in desc:
            add("needs-confirmation", cid, "missing note")
        if "run-last" in labels and RUN_LABELS["run-last"] not in desc:
            add("run-last", cid, "Run last note missing")
        if _credentials(txt):
            add("credentials", cid, "possible real credential")
        if c.get("status") != "New" or c.get("owner") != "":
            add("fields", cid, "status/owner")

    if plan is not None:
        for t, applies, why in _plan_rows(plan):
            tn = normalise_ui_type(t)
            if applies and not why.startswith("Covered by") and not any(tn in _ui_types(c) for c in cases):
                add("ui type", t, "applies but no case is tagged with it")

    issues += _agent_checks(cases, settings, ui_map)
    return issues


def _agent_checks(cases: list[dict], settings: dict, ui_map: dict | None) -> list[Issue]:
    """T14 checks. Each one skips when its input is missing, so Phase 0 (gold) data gives no issues."""
    out: list[Issue] = []
    known = all_labels(settings) if settings.get("page_labels") is not None and "type_labels" in settings else None
    cats, prios, mods = settings.get("categories"), settings.get("priorities"), settings.get("modules")
    amap_ids = None
    if ui_map is not None:
        amap_ids = [str(a.get("id", "")) for a in ui_map.get("assumptions", []) if isinstance(a, dict)]
    for c in cases:
        cid = c["id"]
        # QMetry lists (needs settings)
        if known:
            bad = [l for l in c.get("labels") or [] if l not in known]
            if bad:
                out.append(Issue("qmetry", cid, f"labels not in QMetry settings: {', '.join(bad)}"))
        if cats and c.get("category") not in cats:
            out.append(Issue("qmetry", cid, f"category '{c.get('category')}' not in QMetry settings"))
        if prios and c.get("priority") not in prios:
            out.append(Issue("qmetry", cid, f"priority '{c.get('priority')}' not in QMetry settings"))
        if mods and c.get("module") not in mods:
            out.append(Issue("qmetry", cid, f"module '{c.get('module')}' not in QMetry settings"))
        # estimate and cleanup (agent cases only)
        if _is_agent_case(c):
            exp = estimate_minutes(c)
            if c.get("estimated_minutes") != exp:
                out.append(Issue("estimate", cid, f"estimated_minutes {c.get('estimated_minutes')} != {exp}"))
        if c.get("saves_data"):
            steps = c.get("steps") or []
            save_at = next((i for i, s in enumerate(steps) if _SAVE.search(s.get("step_description", ""))), None)
            later = steps[save_at + 1:] if save_at is not None else steps
            if not any(_RESTORE.search(s.get("step_description", "") + " " + s.get("expected_outcome", ""))
                       for s in later):
                out.append(Issue("cleanup", cid, "saves data but no later step puts the original value back"))
        # assumption IDs (needs ui_map)
        if amap_ids is not None:
            for tok in sorted(set(_ASSUMPTION_ID.findall(c.get("description", "")))):
                if not any(i == tok or i.endswith(" " + tok) or i.endswith("-" + tok) for i in amap_ids):
                    out.append(Issue("assumptions", cid, f"cites assumption {tok} not in the UI map"))
    return out
