"""Step 3: UI mapper (LLM) - names, assumptions, questions - with code checks."""
from __future__ import annotations

import re

from testcase_gen.agent.knowledge import PAGE_PREFIX, Knowledge
from testcase_gen.agent.llm import render


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


def _answered_refs(kn: Knowledge, story_key: str) -> tuple[set[str], set[str]]:
    """source_refs and normalised texts already answered (questions answered by a decision)."""
    refs, texts = set(), set()
    for q in kn.questions():
        if q.get("status") == "answered" and q.get("story") == story_key:
            if q.get("source_ref"):
                refs.add(q["source_ref"])
            texts.add(_norm(q.get("text", "")))
    return refs, texts


def check_ui_map(ui_map: dict) -> list[str]:
    return [f"question without source: {q.get('text', '')[:60]!r}"
            for q in ui_map.get("questions", []) if not q.get("source")]


def map_ui(model: dict, story: dict, kn: Knowledge, client, *, log=None) -> dict:
    label = story["page_labels"][0]
    prefix = PAGE_PREFIX.get(label, label)
    pd = kn.page_doc(label)
    decisions = kn.decisions(story=story["key"])
    ctx = {"story_key": story["key"], "story": story, "page_model": model, "prefix": prefix,
           "page_assumptions": pd.assumptions, "decisions": decisions}
    blob = str(story) + str(model)
    referenced = {a["id"] for a in pd.assumptions
                  if re.search(rf"\b{re.escape(a['id'].split()[-1])}\b", blob)}
    ids = [a["id"] for a in pd.assumptions]
    out = client.complete_json("map_ui", render("map_ui", ctx), "ui_map",
                               extra_check=check_ui_map)
    # dedupe assumption IDs (keep first), keep page-doc texts for page-doc IDs
    seen, assumptions = set(), []
    page_text = {a["id"]: a for a in pd.assumptions}
    for a in out["assumptions"]:
        if a["id"] in seen:
            (log or (lambda *_: None))("duplicate_assumption", a["id"])
            continue
        seen.add(a["id"])
        assumptions.append(a)
    # page-doc assumptions the story or page model refers to are always kept (added in code)
    for aid in ids:
        if aid in referenced and aid not in seen:
            assumptions.append(page_text[aid])
            seen.add(aid)
    out["assumptions"] = assumptions
    # drop questions already answered
    refs, texts = _answered_refs(kn, story["key"])
    kept, n = [], 0
    for q in out["questions"]:
        if q.get("source_ref") in refs or _norm(q["text"]) in texts:
            (log or (lambda *_: None))("dropped_answered", q.get("source_ref") or q["text"][:60])
            continue
        n += 1
        q["id"] = f"tmp-{n}"
        q.setdefault("default_label", "needs-confirmation")
        kept.append(q)
    out["questions"] = kept
    out["page_assumptions"] = [page_text[i] for i in ids if i in seen]
    return out
