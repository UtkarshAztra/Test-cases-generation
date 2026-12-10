"""Review details for one story: playbook adherence per case, AC coverage, review rounds and open items.

Built from what generate already saves (spec Phase1/improvements/review-details/02):
- the case file's `review_rounds`, `open_flags`, `acceptance_criteria` and live `test_cases[].covers`;
- code rule-checker issues re-run by the caller on the saved cases (`check_rules.check`, pure code);
- the agent's own version of the cases (from `history/`) to tell which cases were edited since review;
- `steps/` files, only to show what each fix round changed.
Pure: no I/O, no LLM, never raises, never mutates its input. Wording: "playbook adherence" and "coverage".
"""
from __future__ import annotations

import re

RULES = [
    {"id": "Q1", "short": "One goal", "group": "playbook", "by": "both",
     "text": "One goal per test case."},
    {"id": "Q2", "short": "Preconditions", "group": "playbook", "by": "both",
     "text": "Preconditions are stated (e.g. \"user is logged in and is on the Supply Protection page\")."},
    {"id": "Q3", "short": "Steps clear", "group": "playbook", "by": "both",
     "text": "Steps are numbered, short and say exactly where to click or type, using the on-screen names."},
    {"id": "Q4", "short": "Exact test data", "group": "playbook", "by": "reviewer",
     "text": "Exact test data is given wherever input is needed."},
    {"id": "Q5", "short": "Clear pass/fail outcome", "group": "playbook", "by": "reviewer",
     "text": "Every expected outcome is clearly pass or fail and names the exact message or state."},
    {"id": "Q6", "short": "No vague words", "group": "playbook", "by": "both",
     "text": "No vague words such as \"works\", \"correctly\", \"properly\" or \"as expected\"."},
    {"id": "Q7", "short": "Independent and repeatable", "group": "playbook", "by": "both",
     "text": "Cases are independent and repeatable."},
    {"id": "Q8", "short": "Lists ACs covered", "group": "playbook", "by": "both",
     "text": "Every case lists the acceptance criteria it covers (in the Description)."},
    {"id": "P1", "short": "Priority fits", "group": "playbook", "by": "reviewer",
     "text": "Priority follows the priority rules: Critical = main purpose of the story; High = each acceptance "
             "criterion's main check, data kept after saving; Medium = validation, boundaries, negative input, "
             "messages and states; Low = layout, Figma match, cosmetic issues."},
    {"id": "A1", "short": "Only given sources", "group": "agent", "by": "reviewer",
     "text": "Use only the sources given. Do not invent fields, buttons, messages or behaviour."},
    {"id": "A2", "short": "No real credentials", "group": "agent", "by": "both",
     "text": "Never put real credentials, emails or addresses in a case; use the placeholders."},
    {"id": "A3", "short": "Labels and run notes", "group": "agent", "by": "code",
     "text": "Page label first; known-defect, blocked, needs-confirmation and run-last notes match the labels; "
             "Status New and Owner empty; the Description has every part."},
    {"id": "A4", "short": "UI cases only", "group": "agent", "by": "reviewer",
     "text": "UI test cases only: no security, API/backend or performance cases."},
]
OTHER = {"id": "O", "short": "Other reviewer note", "group": "agent", "by": "reviewer", "text": ""}
BY_ID = {r["id"]: r for r in RULES + [OTHER]}

# order matters: the first keyword found wins
_KEYWORDS = [
    ("ui test cases only", "A4"), ("one goal", "Q1"), ("precondition", "Q2"), ("steps are numbered", "Q3"),
    ("exact test data", "Q4"), ("expected outcome", "Q5"), ("vague", "Q6"), ("repeatable", "Q7"),
    ("independent", "Q7"), ("acceptance criteria it covers", "Q8"), ("priority", "P1"),
    ("only the sources", "A1"), ("invent", "A1"), ("credential", "A2"),
]
_STORY_LEVEL = {"coverage", "ui type", "ids", "qmetry"}
_A3_KINDS = {"labels", "known-defect", "blocked", "needs-confirmation", "run-last", "fields"}
_DESC_PART = {"Goal:": "Q1", "Preconditions:": "Q2", "Acceptance criteria covered:": "Q8", "Assumptions:": "A3"}
_AC = re.compile(r"\bAC\d+\b")
EDITABLE = ("summary", "priority", "steps", "covers")
DIFF_FIELDS = [("summary", "summary"), ("priority", "priority"), ("steps", "steps"), ("covers", "ACs"),
               ("labels", "labels"), ("ui_test_types", "types"), ("description_parts", "notes")]
DETAIL_MAX = 160
BANNER = "Reviewer findings may be out of date; edits since the review can't be told apart."
NOT_AVAILABLE = "Change details not available for this round"


def rule_id(text) -> str:
    """Map the reviewer's free rule text to a rule ID; 'O' when nothing matches."""
    t = str(text or "").lower()
    for kw, rid in _KEYWORDS:
        if kw in t:
            return rid
    return "O"


def kind_rule(kind, detail="") -> str | None:
    """Map a code rule-checker issue to a rule ID; None for story-level kinds."""
    k = str(kind or "")
    if k in _STORY_LEVEL:
        return None
    if k == "vague word":
        return "Q6"
    if k == "empty step":
        return "Q3"
    if k == "not-repeatable":
        return "Q7"
    if k == "credentials":
        return "A2"
    if k == "description":
        for part, rid in _DESC_PART.items():
            if part in str(detail or ""):
                return rid
        return "A3"
    return "A3"  # _A3_KINDS and any future kind


def _list(v) -> list:
    return v if isinstance(v, list) else []


def _dict(v) -> dict:
    return v if isinstance(v, dict) else {}


def _cut(s) -> str:
    s = str(s or "")
    return s if len(s) <= DETAIL_MAX else s[:DETAIL_MAX - 1] + "…"


def _acs(raw) -> list[tuple[str, str]]:
    if isinstance(raw, dict):
        return [(str(k), str(v or "")) for k, v in raw.items()]
    out = []
    for a in _list(raw):
        if isinstance(a, dict) and a.get("id"):
            out.append((str(a["id"]), str(a.get("text") or "")))
    return out


def _keys(rnd) -> set:
    """Comparable identity of a round's findings (text-free, so `redact()` doesn't matter)."""
    r = _dict(rnd)
    ks = set()
    for q in _list(r.get("quality_issues")):
        if isinstance(q, dict):
            ks.add(("q", q.get("case"), rule_id(q.get("rule"))))
    for i in _list(r.get("rule_issues")):
        if isinstance(i, dict):
            ks.add(("r", i.get("case"), i.get("kind")))
    for f in _list(r.get("flags")):
        if isinstance(f, dict):
            ks.add(("f", f.get("type"), tuple(sorted(set(_AC.findall(str(f.get("reason") or "")))))))
    return ks


def _case_map(v) -> dict:
    return {c["id"]: c for c in _list(v) if isinstance(c, dict) and c.get("id")}


def _diff(before, after) -> tuple[list, list, list]:
    b, a = _case_map(before), _case_map(after)
    changed = []
    for cid, c in a.items():
        if cid in b:
            fields = [label for f, label in DIFF_FIELDS if b[cid].get(f) != c.get(f)]
            if fields:
                changed.append({"case": cid, "fields": fields})
    return changed, [x for x in a if x not in b], [x for x in b if x not in a]


def _edited_flags(data: dict, cases: list, baseline) -> tuple[dict, str | None]:
    ui = _dict(data.get("ui"))
    if ui.get("source", "agent") == "agent":
        return {c["id"]: False for c in cases}, None
    if baseline is None:
        return {c["id"]: None for c in cases}, BANNER
    base = _dict(baseline)
    out = {}
    for c in cases:
        b = base.get(c["id"])
        out[c["id"]] = b is None or any(c.get(k) != _dict(b).get(k) for k in EDITABLE)
    return out, None


def _empty() -> dict:
    return {"available": False, "error": True}


def summarise(data, *, live_issues=None, baseline_cases=None, steps=None) -> dict:
    try:
        return _summarise(_dict(data), _list(live_issues), baseline_cases, _dict(steps))
    except Exception:  # noqa: BLE001 - the panel must never break the story view
        return _empty()


def _summarise(data: dict, live: list, baseline, steps: dict) -> dict:
    cases = [c for c in _list(data.get("test_cases")) if isinstance(c, dict) and c.get("id")]
    ids = [c["id"] for c in cases]
    rounds_raw = [r for r in _list(data.get("review_rounds")) if isinstance(r, dict)]
    last = rounds_raw[-1] if rounds_raw else {}
    edited, banner = _edited_flags(data, cases, baseline)

    # ---- per-case rule results
    rows: dict[str, dict[str, dict]] = {cid: {} for cid in ids}

    def put(cid, rid, state, by, detail, fix=""):
        r = rows[cid].get(rid)
        if r is None:
            rows[cid][rid] = {"id": rid, "short": BY_ID[rid]["short"], "group": BY_ID[rid]["group"],
                              "state": state, "by": by, "detail": _cut(detail), "fix": _cut(fix),
                              "text": BY_ID[rid]["text"]}
            return
        if r["state"] == "stale" and state == "fail":
            r.update(state="fail", by=by, detail=_cut(detail), fix=_cut(fix))
            return
        if r["state"] == state:
            if by != r["by"]:
                r["by"] = "both"
            if detail and detail not in r["detail"]:
                r["detail"] = _cut(f"{r['detail']} · {detail}" if r["detail"] else detail)

    for i in live:
        i = _dict(i)
        cid, rid = i.get("case"), kind_rule(i.get("kind"), i.get("detail"))
        if rid and cid in rows:
            put(cid, rid, "fail", "code", f"{i.get('kind')}: {i.get('detail') or ''}".strip(": "))
    for c in cases:
        if not _list(c.get("covers")):
            put(c["id"], "Q8", "fail", "code", "This case does not list an acceptance criterion.")
    other_notes = 0
    for q in _list(last.get("quality_issues")):
        q = _dict(q)
        cid = q.get("case")
        if cid not in rows:
            continue
        rid = rule_id(q.get("rule"))
        detail = q.get("detail") or ""
        if rid == "O":
            other_notes += 1
            detail = f"{q.get('rule') or ''}: {detail}".strip(": ")
        put(cid, rid, "stale" if edited.get(cid) is True else "fail", "reviewer", detail, q.get("fix") or "")

    order = {r["id"]: n for n, r in enumerate(RULES + [OTHER])}
    per_case, top = {}, {}
    with_issues = pass_all = 0
    for cid in ids:
        rs = sorted(rows[cid].values(), key=lambda r: order[r["id"]])
        fails = [r for r in rs if r["state"] == "fail"]
        stale = [r for r in rs if r["state"] == "stale"]
        with_issues += bool(fails)
        pass_all += not fails and not stale
        for r in fails:
            top.setdefault(r["id"], []).append(cid)
        per_case[cid] = {"edited": edited.get(cid), "added": edited.get(cid) is True and baseline is not None
                         and cid not in _dict(baseline), "fails": len(fails), "rules": rs}
    top_rules = [{"id": rid, "short": BY_ID[rid]["short"], "cases": cs}
                 for rid, cs in sorted(top.items(), key=lambda kv: (-len(kv[1]), order[kv[0]]))]

    # ---- coverage
    flags = [_dict(f) for f in _list(last.get("flags"))]
    acs = []
    for ac, text in _acs(data.get("acceptance_criteria")):
        cov = [c["id"] for c in cases if ac in _list(c.get("covers"))]
        notes = [{"text": str(f.get("reason") or ""), "case": f.get("case"), "type": f.get("type")}
                 for f in flags if ac in _AC.findall(str(f.get("reason") or ""))]
        acs.append({"id": ac, "text": text, "cases": cov, "state": "covered" if cov else "gap", "notes": notes})
    type_notes = sum(1 for f in flags if not _AC.findall(str(f.get("reason") or "")))
    coverage = {"acs": acs, "covered": sum(a["state"] == "covered" for a in acs), "total": len(acs),
                "type_notes": type_notes}

    # ---- rounds
    rounds = []
    n_last = len(rounds_raw)
    for n, r in enumerate(rounds_raw, 1):
        rn = r.get("round") if isinstance(r.get("round"), int) else n
        item = {"round": rn,
                "counts": {"rule": len(_list(r.get("rule_issues"))), "flag": len(_list(r.get("flags"))),
                           "quality": len(_list(r.get("quality_issues")))},
                "fixed": n < n_last, "changed": None, "added": [], "removed": [], "note": None, "vs_prev": None,
                "findings": _findings(r)}
        if item["fixed"]:
            saved = steps.get(f"5-review-round-{rn}")
            before = steps.get("4-cases-written") if rn == 1 else steps.get(f"5-cases-fixed-round-{rn}")
            after = steps.get(f"5-cases-fixed-round-{rn + 1}")
            if saved is not None and _keys(saved) == _keys(r) and before is not None and after is not None:
                item["changed"], item["added"], item["removed"] = _diff(before, after)
            else:
                item["note"] = NOT_AVAILABLE
        if n > 1:
            a, b = _keys(rounds_raw[n - 2]), _keys(r)
            item["vs_prev"] = {"gone": len(a - b), "still": len(a & b), "new": len(b - a)}
        rounds.append(item)

    # ---- still open
    story = str(data.get("story") or "")
    case_re = re.compile(re.escape(story) + r"-TC\d+" if story else r"\b[A-Z][A-Z0-9]*-\d+-TC\d+\b")
    open_items = []
    for f in _list(data.get("open_flags")):
        f = _dict(f)
        flag = str(f.get("flag") or "")
        group = "Rule issues" if flag.startswith("Rule issue") else (
            "Coverage notes" if flag.startswith("Missing ") else "Quality")
        m = case_re.search(str(f.get("detail") or ""))
        cid = m.group(0) if m else None
        open_items.append({"group": group, "flag": flag, "detail": str(f.get("detail") or ""),
                           "action": str(f.get("action") or ""), "case": cid,
                           "edited": bool(cid and edited.get(cid) is True)})

    return {
        "available": bool(rounds_raw),
        "reviewed_at": data.get("generated"),
        "rule_count": len(RULES),
        "totals": {"cases": len(ids), "pass_all": pass_all, "with_issues": with_issues,
                   "edited_since_review": sum(1 for v in edited.values() if v is True),
                   "other_notes": other_notes},
        "top_rules": top_rules,
        "rules": [{k: r[k] for k in ("id", "short", "group", "by", "text")} for r in RULES],
        "cases": per_case,
        "coverage": coverage,
        "rounds": rounds,
        "open": open_items,
        "banner": banner,
    }


def _findings(r: dict) -> list[dict]:
    out = []
    for i in _list(r.get("rule_issues")):
        i = _dict(i)
        out.append({"kind": "rule", "case": i.get("case"), "text": f"{i.get('kind')}: {i.get('detail') or ''}"})
    for f in _list(r.get("flags")):
        f = _dict(f)
        out.append({"kind": "flag", "case": f.get("case"), "text": f"Missing {f.get('type')}: {_cut(f.get('reason'))}"})
    for q in _list(r.get("quality_issues")):
        q = _dict(q)
        rid = rule_id(q.get("rule"))
        out.append({"kind": "quality", "case": q.get("case"),
                    "text": f"{BY_ID[rid]['short'] if rid != 'O' else q.get('rule')}: {_cut(q.get('detail'))}"})
    return out
