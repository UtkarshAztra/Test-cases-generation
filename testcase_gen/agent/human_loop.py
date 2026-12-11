"""Part C: questions to the team, decisions, targeted regeneration, version diff.

The agent never answers its own questions: decisions are only written by
`record_decision` (the `decide` command), from an answer file a person wrote.
"""
from __future__ import annotations

import json
import re
import threading
from datetime import date
from pathlib import Path

from testcase_gen.agent import schemas
from testcase_gen.agent.knowledge import DEFAULT_ROOT

CASE_ID_RE = re.compile(r"\b[A-Z]+-\d+-TC\d{2,}\b")
# serialises writes to questions.json / decisions.json inside one process (the UI server)
_LOCK = threading.RLock()


class AlreadyAnswered(RuntimeError):
    pass


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


def _dec_dir(kn_root) -> Path:
    return Path(kn_root or DEFAULT_ROOT) / "decisions"


def _load(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def _db(store):
    """The store when decisions live in a database; None = the files under knowledge/decisions/ (as always)."""
    return store if store is not None and getattr(store, "kind", "files") != "files" else None


def _get(r, key, default=None):
    return getattr(r, key, None) if not isinstance(r, dict) else r.get(key, default)


# ------------------------------------------------------------------ questions
def _cases_citing(cases: list[dict], ref: str, also: list[str] | None = None) -> list[str]:
    if not ref:
        return []
    tokens = [ref] + [a for a in (also or []) if a]
    m = re.search(r"\b(A\d+|OQ\d+)\b", ref)
    if m:
        tokens.append(m.group(1))
    out = []
    for c in cases:
        desc = c.get("description", "")
        if any(re.search(rf"(?<![\w-]){re.escape(t)}(?![\w-])", desc) for t in tokens):
            out.append(c["id"])
    return out


def _candidates(story_results: list, run_results: list | None) -> list[dict]:
    cands = []
    for r in story_results:
        key = r.key if not isinstance(r, dict) else r["story"]
        cases = _get(r, "cases", []) or []
        page = None
        st = _get(r, "story", {})
        if isinstance(st, dict):
            page = (st.get("page_labels") or [None])[0]
        oq_assumption = {o["id"]: o.get("source_assumption") for o in (st or {}).get("open_questions", [])} \
            if isinstance(st, dict) else {}
        for q in (_get(r, "questions", []) or []):
            src = (q.get("source") or "").lower()
            ref = q.get("source_ref", "")
            m = re.search(r"\bOQ\d+\b", ref)
            linked = [oq_assumption.get(m.group(0))] if m else []
            cands.append({"source": "story_oq" if "oq" in ref.lower() or src == "story" else "mapper",
                          "source_ref": ref, "story": key, "page": page, "text": q["text"],
                          "cases_affected": _cases_citing(cases, ref, linked),
                          "default_label": q.get("default_label") or "needs-confirmation"})
        for f in (_get(r, "open_flags", []) or []):
            cands.append({"source": "reviewer", "source_ref": f.get("flag", ""), "story": key, "page": page,
                          "text": f"{f.get('flag', '')}: {f.get('detail', '')}".strip(": "),
                          "cases_affected": sorted(set(CASE_ID_RE.findall(f.get("detail", "")))),
                          "default_label": "open-flag"})
    for rr in run_results or []:
        if rr.get("result") == "Fail":
            cands.append({"source": "test_run", "source_ref": rr["test_id"], "story": rr["story"], "page": None,
                          "text": (f"{rr['test_id']} failed unexpectedly at step {rr.get('failed_at_step')}: "
                                   f"expected {rr.get('expected')!r}, saw {rr.get('actual')!r}. "
                                   "Is this a defect, or should the expected result change?"),
                          "cases_affected": [rr["test_id"]], "default_label": "needs-confirmation"})
    return cands


def collect_questions(story_results: list, run_results: list | None = None, path: Path | None = None,
                      store=None) -> list[dict]:
    db = _db(store)
    path = Path(path or _dec_dir(None) / "questions.json")
    with _LOCK:
        existing = db.questions() if db else _load(path, [])
        by_ref = {(q["story"], q.get("source_ref", "")): q for q in existing if q.get("source_ref")}
        by_text = {(q["story"], _norm(q["text"])): q for q in existing}
        top = max([int(q["id"][1:]) for q in existing] + [0])
        today = date.today().isoformat()
        for c in _candidates(story_results, run_results):
            hit = by_ref.get((c["story"], c["source_ref"])) if c["source_ref"] else None
            hit = hit or by_text.get((c["story"], _norm(c["text"])))
            if hit:
                if hit["status"] == "open":  # refresh affected cases while still open
                    hit["cases_affected"] = sorted(set(hit.get("cases_affected", [])) | set(c["cases_affected"]))
                continue
            top += 1
            q = {"id": f"Q{top}", "status": "open", "raised": today, "decision": None, **c}
            existing.append(q)
            if c["source_ref"]:
                by_ref[(c["story"], c["source_ref"])] = q
            by_text[(c["story"], _norm(c["text"]))] = q
        for q in existing:
            errs = schemas.validate("question", q)
            if errs:
                raise ValueError(f"invalid question {q.get('id')}: {errs}")
        if db:
            db.save_questions(existing)
            return existing
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")
        path.with_suffix(".md").write_text(render_questions_md(existing), encoding="utf-8")
    return existing


def render_questions_md(qs: list[dict]) -> str:
    lines = ["# Questions for the team", "",
             "Answer a question by writing an answer file and running "
             "`testcase-gen decide --id <Qn> --file <answer.md>`.", ""]
    for status in ("open", "answered", "withdrawn"):
        group = [q for q in qs if q["status"] == status]
        if not group:
            continue
        lines += [f"## {status.title()} ({len(group)})", ""]
        for q in group:
            lines.append(f"- **{q['id']}** [{q['story']}] ({q['source']}: {q.get('source_ref', '')}) {q['text']}"
                         + (" (ask the team)" if q.get("ask_team") else ""))
            if q.get("cases_affected"):
                lines.append(f"  - Cases: {', '.join(q['cases_affected'])}; meanwhile: {q.get('default_label', '')}")
            if q.get("decision"):
                lines.append(f"  - Decision: {q['decision']}")
        lines.append("")
    return "\n".join(lines)


# ------------------------------------------------------------------ decisions
def parse_answer(text: str) -> dict:
    """Answer file: 'Key: value' lines (Decided, Why, What would change it, Date, Removed, Changed,
    Labelled <label>). Values may continue on following indented/bullet lines."""
    fields: dict[str, str] = {}
    cur = None
    for line in text.splitlines():
        m = re.match(r"^\s*[-*]?\s*\**([A-Za-z][A-Za-z \-]+?)\**\s*:\s*(.*)$", line)
        if m and m.group(1).strip().lower() in {"decided", "why", "what would change it", "date", "removed", "changed"} \
                or (m and m.group(1).strip().lower().startswith("labelled")):
            cur = m.group(1).strip().lower()
            fields[cur] = m.group(2).strip()
        elif cur and line.strip() and not line.lstrip().startswith("#"):
            fields[cur] = (fields[cur] + " " + line.strip().lstrip("-* ")).strip()
    if not fields.get("decided") or not fields.get("why"):
        raise ValueError("answer file needs 'Decided:' and 'Why:' lines")
    ids = lambda s: CASE_ID_RE.findall(s or "")  # noqa: E731
    labelled = {k.split(None, 1)[1].strip(): ids(v) for k, v in fields.items() if k.startswith("labelled ")}
    return {"decided": fields["decided"], "why": fields["why"], "would_change_it": fields.get("what would change it"),
            "date": fields.get("date") or date.today().isoformat(),
            "cases_affected": {"removed": ids(fields.get("removed")), "changed": ids(fields.get("changed")),
                               "labelled": labelled}}


def render_decisions_md(decisions: list[dict]) -> str:
    from testcase_gen.tools.migrate_decisions import render_md
    return render_md(decisions)


def record_decision(question_id: str, answer_path: Path, kn_root=None, store=None) -> dict:
    """The `decide` command: parse a person's answer file and record it."""
    return record_answer(question_id, parse_answer(Path(answer_path).read_text(encoding="utf-8")), kn_root,
                         store=store)


def record_answer(question_id: str, ans: dict, kn_root=None, also=(), store=None) -> dict:
    """Record a parsed answer (see `parse_answer`) as a decision and mark the question answered.

    `also`: ids of repeats of the same question; they are marked answered by the same decision."""
    d_dir = _dec_dir(kn_root)
    db = _db(store)
    with _LOCK:
        qs = db.questions() if db else _load(d_dir / "questions.json", [])
        q = next((x for x in qs if x["id"] == question_id), None)
        if q is None:
            raise KeyError(question_id)
        if q["status"] == "answered":
            raise AlreadyAnswered(f"{question_id} is already answered by {q.get('decision')}")
        decisions = db.decisions() if db else _load(d_dir / "decisions.json", [])
        top = max([int(d["id"].split("-")[1]) for d in decisions] + [0])
        stories = sorted({q["story"]} | {c.rsplit("-TC", 1)[0] for c in ans["cases_affected"]["removed"]
                                         + ans["cases_affected"]["changed"]
                                         + [x for v in ans["cases_affected"]["labelled"].values() for x in v]})
        dec = {"id": f"D-{top + 1:03d}", "date": ans["date"], "question": question_id, "decided": ans["decided"],
               "why": ans["why"], "stories": stories, "pages": [q["page"]] if q.get("page") else [],
               "cases_affected": ans["cases_affected"], "would_change_it": ans["would_change_it"], "legacy_ref": None}
        errs = schemas.validate("decision", dec)
        if errs:
            raise ValueError(f"invalid decision: {errs}")
        decisions.append(dec)
        q["status"], q["decision"] = "answered", dec["id"]
        for x in qs:
            if x["id"] in set(also) and x["id"] != question_id and x["status"] == "open":
                x["status"], x["decision"] = "answered", dec["id"]
        if db:
            db.save_decisions(decisions)
            db.save_questions(qs)
            return dec
        (d_dir / "decisions.json").write_text(json.dumps(decisions, indent=2, ensure_ascii=False), encoding="utf-8")
        (d_dir / "decisions.md").write_text(render_decisions_md(decisions), encoding="utf-8")
        (d_dir / "questions.json").write_text(json.dumps(qs, indent=2, ensure_ascii=False), encoding="utf-8")
        (d_dir / "questions.md").write_text(render_questions_md(qs), encoding="utf-8")
    return dec


def mark_ask_team(ids, on: bool, kn_root=None, store=None) -> list[dict]:
    """Mark (or unmark) open questions as "ask the team later". Status stays open."""
    d_dir = _dec_dir(kn_root)
    db = _db(store)
    with _LOCK:
        qs = db.questions() if db else _load(d_dir / "questions.json", [])
        by_id = {q["id"]: q for q in qs}
        missing = [i for i in ids if i not in by_id]
        if missing:
            raise KeyError(missing[0])
        changed = []
        for i in ids:
            q = by_id[i]
            if q["status"] != "open":
                continue
            if on:
                q["ask_team"] = date.today().isoformat()
            else:
                q.pop("ask_team", None)
            errs = schemas.validate("question", q)
            if errs:
                raise ValueError(f"invalid question {i}: {errs}")
            changed.append(q)
        if db:
            db.save_questions(qs)
            return changed
        (d_dir / "questions.json").write_text(json.dumps(qs, indent=2, ensure_ascii=False), encoding="utf-8")
        (d_dir / "questions.md").write_text(render_questions_md(qs), encoding="utf-8")
    return changed


# ------------------------------------------------------------------ regeneration
def affected_stories(decisions: list[dict]) -> list[str]:
    out = set()
    for d in decisions:
        out |= set(d.get("stories", []))
        ca = d.get("cases_affected") or {}
        for cid in ca.get("removed", []) + ca.get("changed", []) + \
                [x for v in (ca.get("labelled") or {}).values() for x in v]:
            out.add(cid.rsplit("-TC", 1)[0])
    return sorted(out)


def pending_decisions(cfg) -> dict[str, list[dict]]:
    """{story: [decisions not yet in that story's last output decisions_applied]} for generated stories."""
    from testcase_gen.storage import get_store
    db = _db(get_store(cfg))
    decisions = db.decisions() if db else _load(_dec_dir(cfg.knowledge_dir) / "decisions.json", [])
    out = {}
    docs = db.case_files() if db else (json.loads(p.read_text(encoding="utf-8"))
                                       for p in sorted(Path(cfg.out_dir).glob("*/*-testcases.json")))
    for d in docs:
        applied = set(d.get("decisions_applied") or [])
        pend = [x for x in decisions if d["story"] in affected_stories([x]) and x["id"] not in applied]
        if pend:
            out[d["story"]] = pend
    return out


def stories_to_regenerate(cfg) -> list[str]:
    return sorted(pending_decisions(cfg))


# ------------------------------------------------------------------ diff
DIFF_FIELDS = ("summary", "priority", "description", "steps", "covers", "ui_test_types", "category")


def diff_versions(prev: list[dict], new: list[dict]) -> dict:
    p = {c["id"]: c for c in prev}
    n = {c["id"]: c for c in new}
    changed, relabelled = {}, {}
    for cid in sorted(set(p) & set(n)):
        fields = [f for f in DIFF_FIELDS if p[cid].get(f) != n[cid].get(f)]
        if fields:
            changed[cid] = fields
        a, b = set(p[cid].get("labels", [])), set(n[cid].get("labels", []))
        if a != b:
            relabelled[cid] = {"added": sorted(b - a), "removed": sorted(a - b)}
    return {"added": sorted(set(n) - set(p)), "removed": sorted(set(p) - set(n)),
            "changed": changed, "relabelled": relabelled}


def render_change_list(story: str, changes: dict, decisions_new: list[str]) -> str:
    lines = [f"# Changes for {story} ({date.today().isoformat()})", "",
             f"Decisions newly applied: {', '.join(decisions_new) or 'none'}", "",
             f"- Added: {len(changes['added'])}", f"- Removed: {len(changes['removed'])}",
             f"- Changed: {len(changes['changed'])}", f"- Relabelled: {len(changes['relabelled'])}", ""]
    if changes["added"]:
        lines += ["## Added", ""] + [f"- {c}" for c in changes["added"]] + [""]
    if changes["removed"]:
        lines += ["## Removed", ""] + [f"- {c}" for c in changes["removed"]] + [""]
    if changes["changed"]:
        lines += ["## Changed", ""] + [f"- {c}: {', '.join(f)}" for c, f in changes["changed"].items()] + [""]
    if changes["relabelled"]:
        lines += ["## Relabelled", ""]
        for c, d in changes["relabelled"].items():
            lines.append(f"- {c}: +{', '.join(d['added']) or '-'} / -{', '.join(d['removed']) or '-'}")
        lines.append("")
    lines.append("The Testing Lead reviews this list before importing the Excel into QMetry.")
    return "\n".join(lines)


def write_change_list(story: str, changes: dict, decisions_new: list[str], out_dir: Path) -> Path:
    p = Path(out_dir) / "changes" / f"{date.today().isoformat()}-{story}-changes.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(render_change_list(story, changes, decisions_new), encoding="utf-8")
    return p
