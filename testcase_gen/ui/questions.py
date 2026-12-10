"""Open questions for the chat (spec Phase1/improvements/open-questions-chat/04).

Builds one entry per open question per story from the existing store (`questions.json`) and the Jira
story's open questions (OQ1…) in the cached story list. Repeats are merged: story OQs by their OQ number,
other questions by normalised text. Pure: no I/O, no LLM; texts are redacted; never raises.
"""
from __future__ import annotations

import re

from testcase_gen.agent.human_loop import _cases_citing, _norm
from testcase_gen.agent.trace import redact

SOURCE_ORDER = {"story_oq": 0, "mapper": 1, "test_run": 2, "reviewer": 3}
WHY = {
    "story_oq": "Open question written in the story ({oq}).",
    "mapper": "The agent could not confirm this from the story or the page ({ref}).",
    "test_run": "A test failed in a way the cases did not expect ({ref}).",
    "reviewer": "Left open by the reviewer after the last review round.",
}
OPTIONS = {
    "reviewer": ["Fix it on the next generate", "Keep the case as it is"],
    "test_run": ["It is a defect (keep the expected result)", "Change the expected result"],
}
_OQ = re.compile(r"\bOQ\d+\b")
_QN = re.compile(r"^Q(\d+)$")
_AC = re.compile(r"\bAC\d+\b")
_TC = re.compile(r"-(TC\d+)$")


def _oq(ref) -> str | None:
    m = _OQ.search(str(ref or ""))
    return m.group(0) if m else None


def _num(s, rx) -> int:
    m = rx.search(str(s or ""))
    return int(re.sub(r"\D", "", m.group(0))) if m else 10 ** 6


def _list(v) -> list:
    return v if isinstance(v, list) else []


def _dict(v) -> dict:
    return v if isinstance(v, dict) else {}


def _why(source, ref, oq, cases, label) -> str:
    s = WHY.get(source, "Asked by the agent.").format(oq=oq or ref or "", ref=ref or "")
    if source == "reviewer":
        return s + " See also Review details → Still open."
    if cases and label and label != "open-flag":
        n = len(cases)
        s += f" Until answered, {n} case{'s' if n != 1 else ''} {'are' if n != 1 else 'is'} labelled {label}."
    return s


def _acs(text, cases, saved) -> list[str]:
    by_id = {c.get("id"): c for c in _list(saved) if isinstance(c, dict)}
    acs = set(_AC.findall(str(text or "")))
    for cid in cases:
        acs |= {a for a in _list(_dict(by_id.get(cid)).get("covers")) if isinstance(a, str)}
    return sorted(acs, key=lambda a: _num(a, re.compile(r"\d+")))


def _entry(*, eid, ids, stored, source, ref, text, cases, label, ask_team, options, saved, oq) -> dict:
    cases = sorted(set(c for c in cases if isinstance(c, str)))
    return {"id": eid, "ids": ids, "stored": stored, "source": source, "source_ref": ref or "",
            "oq": oq, "text": redact(str(text or ""), True), "why": redact(_why(source, ref, oq, cases, label), True),
            "options": [str(o) for o in _list(options)] or OPTIONS.get(source, []), "cases": cases,
            "acs": _acs(text, cases, saved), "default_label": label or "", "ask_team": bool(ask_team)}


def _block(row: dict, mine: list[dict], saved: list, closed_oqs: frozenset = frozenset()) -> dict:
    ik, key = row.get("internal_key") or row.get("key"), row.get("key") or row.get("internal_key")
    groups: dict = {}
    for q in mine:
        oq = _oq(q.get("source_ref")) if q.get("source") == "story_oq" else None
        k = ("oq", oq) if oq else ("t", _norm(q.get("text") or ""))
        groups.setdefault(k, []).append(q)
    jira = {}
    for o in _list(_dict(row.get("story")).get("open_questions")):
        if isinstance(o, dict) and _OQ.fullmatch(str(o.get("id") or "")):
            jira[o["id"]] = o
    entries = []
    for k, qs in groups.items():
        qs = sorted(qs, key=lambda q: _num(q.get("id"), _QN))
        p = qs[0]
        cases = [c for q in qs for c in _list(q.get("cases_affected"))]
        oq = k[1] if k[0] == "oq" else None
        entries.append(_entry(eid=p["id"], ids=[q["id"] for q in qs], stored=True, source=p.get("source") or "",
                              ref=p.get("source_ref"), text=p.get("text"), cases=cases,
                              label=p.get("default_label"), ask_team=any(q.get("ask_team") for q in qs),
                              options=p.get("options"), saved=saved, oq=oq))
    for oq, o in jira.items():
        if ("oq", oq) in groups or oq in closed_oqs:  # stored and still open, or already answered / withdrawn
            continue
        ref = f"{ik} {oq}"
        entries.append(_entry(eid=f"{ik}:{oq}", ids=[], stored=False, source="story_oq", ref=ref,
                              text=o.get("text"), cases=_cases_citing(_list(saved), ref), label="needs-confirmation",
                              ask_team=False, options=o.get("options"), saved=saved, oq=oq))
    entries.sort(key=lambda e: (SOURCE_ORDER.get(e["source"], 9),
                                _num(e["oq"], re.compile(r"\d+")) if e["oq"] else _num(e["id"], _QN)))
    return {"key": key, "internal_key": ik, "summary": row.get("summary") or "", "entries": entries}


def entries(stored, story_rows, saved_cases=None) -> list[dict]:
    """One block per story (story-list order), plus blocks for stored questions of stories not in the list."""
    try:
        every = [q for q in _list(stored) if isinstance(q, dict) and q.get("id")]
        stored = [q for q in every if q.get("status") == "open"]
        saved_cases = _dict(saved_cases)
        rows = [r for r in _list(story_rows) if isinstance(r, dict) and (r.get("key") or r.get("internal_key"))]
        blocks, seen = [], set()
        for r in rows:
            ik, key = r.get("internal_key") or r.get("key"), r.get("key") or r.get("internal_key")
            mine = [q for q in stored if q.get("story") in (ik, key)]
            seen |= {q["id"] for q in mine}
            closed = frozenset(_oq(q.get("source_ref")) for q in every
                               if q.get("story") in (ik, key) and q.get("status") != "open" and q.get("source") == "story_oq"
                               and _oq(q.get("source_ref")))
            blocks.append(_block(r, mine, saved_cases.get(ik) or [], closed))
        rest = {}
        for q in stored:
            if q["id"] not in seen:
                rest.setdefault(q.get("story") or "?", []).append(q)
        for st, qs in rest.items():
            blocks.append(_block({"key": st, "internal_key": st}, qs, saved_cases.get(st) or []))
        return blocks
    except Exception:  # noqa: BLE001 - the chat must never break the page
        return []


def order(blocks, selected) -> list[dict]:
    blocks = _list(blocks)
    first = [b for b in blocks if selected and selected in (b.get("key"), b.get("internal_key"))]
    return first + [b for b in blocks if b not in first]


def counts(blocks, selected) -> dict:
    try:
        total = sum(len(_list(b.get("entries"))) for b in _list(blocks))
        sel = [b for b in _list(blocks) if selected and selected in (b.get("key"), b.get("internal_key"))]
        return {"story": len(sel[0]["entries"]) if sel else None, "total": total}
    except Exception:  # noqa: BLE001
        return {"story": None, "total": 0}


def find(blocks, entry_id) -> tuple[dict, dict] | tuple[None, None]:
    for b in _list(blocks):
        for e in _list(b.get("entries")):
            if e["id"] == entry_id or entry_id in e["ids"] or (e.get("oq") and entry_id == f"{b.get('internal_key')}:{e['oq']}"):
                return b, e
    return None, None


def team_text(blocks, today: str) -> tuple[str, int]:
    try:
        lines, n = [f"Questions for the team (TestCase-Gen, {today})"], 0
        for b in _list(blocks):
            marked = [e for e in _list(b.get("entries")) if e.get("ask_team")]
            if not marked:
                continue
            lines += ["", f"{b['key']} · {b.get('summary') or ''}".rstrip(" ·")]
            for i, e in enumerate(marked, 1):
                cases = ", ".join(_TC.search(c).group(1) if _TC.search(c) else c for c in e["cases"])
                lines.append(f"{i}. {e['text']}" + (f" (cases {cases})" if cases else ""))
                n += 1
        return (redact("\n".join(lines), True) if n else ""), n
    except Exception:  # noqa: BLE001
        return "", 0
