"""Step 1 — Story reader: raw Jira search JSON -> schema-valid story input (spec 02 §1)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import schemas
from .rules import load_settings

STORY_RE = re.compile(r"^\s*As an? (.+?), I want (.+?),? so that (.+?)\.", re.I)
NUMBERED_RE = re.compile(r"^\s*\d+[.)]\s+")
ASSUMPTION_RE = re.compile(r"\(([^()]*?\bA\d+)\b[^()]*\)")
OQ_MARKER_RE = re.compile(r"^\s*OPEN QUESTION\b\s*:?\s*", re.I)

FIELD_NAMES = ("Acceptance Criteria", "Open Questions", "Figma Link")


class InputStop(Exception):
    """The story cannot be used as it is: stop with a question for a person (exit 2)."""

    def __init__(self, reason: str, question: str, story: str | None = None):
        super().__init__(f"{story + ': ' if story else ''}{reason}")
        self.reason = reason
        self.question = question
        self.story = story


def load_jira(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def field_ids(names: dict) -> dict[str, str]:
    """Display name -> field id, for every field in the Jira `names` block (case-insensitive lookup).

    Keys are the canonical names in FIELD_NAMES when present, plus every other display name as given."""
    out: dict[str, str] = {}
    by_lower = {str(v).strip().lower(): k for k, v in (names or {}).items()}
    for fid, disp in (names or {}).items():
        out.setdefault(str(disp).strip(), fid)
    for canon in FIELD_NAMES:
        fid = by_lower.get(canon.lower())
        if fid:
            out[canon] = fid
    return out


def _lookup(ids: dict, name: str) -> str | None:
    for k, v in ids.items():
        if k.lower() == name.lower():
            return v
    return None


def _numbered(text: str | None) -> list[str]:
    """Split numbered lines (`1. …`, `2) …`); unnumbered lines continue the previous item."""
    items: list[str] = []
    for line in (text or "").splitlines():
        if NUMBERED_RE.match(line):
            items.append(NUMBERED_RE.sub("", line, count=1).strip())
        elif line.strip() and items:
            items[-1] += "\n" + line.strip()
    return items


def _open_question(n: int, text: str) -> dict:
    m = ASSUMPTION_RE.search(text)
    src = None
    if m:
        src = re.sub(r"\s+", " ", m.group(1)).strip()
    return {"id": f"OQ{n}", "text": OQ_MARKER_RE.sub("", text, count=1).strip(),
            "source_assumption": src, "possible_defect": bool(re.search(r"possible defect", text, re.I))}


def to_story_input(issue: dict, ids: dict, *, knowledge_root=None, assumptions_only: bool = False,
                   warnings: list | None = None, settings: dict | None = None) -> dict:
    """Map one raw Jira issue to the story_input schema.

    Raises InputStop for: no ACs, no story sentence, no page label, unknown page label / missing page doc.
    With assumptions_only=True a missing page doc does not stop; a warning is appended to `warnings`
    (story_input does not allow extra keys, so warnings are returned through that list)."""
    key = issue.get("key", "")
    f = issue.get("fields") or {}
    desc = (f.get("description") or "").strip()

    m = STORY_RE.search(desc)
    if not m:
        raise InputStop("no story sentence",
                        f"{key}: the Description has no 'As a …, I want …, so that …' sentence. What is the story?", key)
    notes = desc[m.end():].strip()

    ac_id = _lookup(ids, "Acceptance Criteria")
    acs = _numbered(f.get(ac_id) if ac_id else None)
    if not acs:
        raise InputStop("no acceptance criteria",
                        f"{key}: no numbered acceptance criteria were found. Please add them to the story.", key)

    oq_id = _lookup(ids, "Open Questions")
    oqs = [_open_question(i, t) for i, t in enumerate(_numbered(f.get(oq_id) if oq_id else None), 1)]

    fig_id = _lookup(ids, "Figma Link")
    fig = f.get(fig_id) if fig_id else None
    if isinstance(fig, str):
        fig = [x.strip() for x in re.split(r"[\s,]+", fig) if x.strip()]

    labels = list(f.get("labels") or [])
    if not labels:
        raise InputStop("no page label",
                        f"{key}: the story has no label. Which page does it test?", key)
    page = labels[0]
    settings = settings if settings is not None else load_settings()
    known = page in settings.get("page_labels", [])
    doc = Path(knowledge_root) / "ui_docs" / page / "page.md" if knowledge_root else None
    has_doc = bool(doc and doc.is_file())
    if not known or not has_doc:
        why = ("page label not in QMetry settings" if not known else "") + \
              (" and " if not known and not has_doc else "") + ("no UI doc for the page" if not has_doc else "")
        q = (f"{key}: page '{page}' has {why}. Is the page built? "
             f"Please add knowledge/ui_docs/{page}/page.md (and the QMetry page label) or correct the label.")
        if not assumptions_only:
            raise InputStop(f"unknown page '{page}': {why}", q, key)
        if warnings is not None:
            warnings.append(f"{key}: {why} for page '{page}'; continuing with assumptions only "
                            "(every case is labelled needs-confirmation).")

    parent = f.get("parent")
    epic = None
    if parent:
        epic = " ".join(x for x in (parent.get("key"), (parent.get("fields") or {}).get("summary")) if x) or None

    out = {
        "key": key,
        "product": (f.get("project") or {}).get("name", ""),
        "summary": f.get("summary", ""),
        "story": {"as_a": m.group(1).strip(), "i_want": m.group(2).strip(), "so_that": m.group(3).strip()},
        "notes": notes,
        "acceptance_criteria": [{"id": f"AC{i}", "text": t} for i, t in enumerate(acs, 1)],
        "figma": fig or None,
        "open_questions": oqs,
        "page_labels": labels,
        "components": [c.get("name", "") for c in (f.get("components") or [])],
        "priority": (f.get("priority") or {}).get("name", ""),
        "epic": epic,
    }
    errs = schemas.validate("story_input", out)
    if errs:
        raise ValueError(f"{key}: story input is not schema-valid: {errs}")
    return out


def read_all(path, *, knowledge_root, assumptions_only: bool = False) -> dict[str, dict]:
    """Every issue in the Jira file -> story input, keyed by story key. Raises InputStop on the first bad story."""
    data = load_jira(path)
    ids = field_ids(data.get("names") or {})
    return {i["key"]: to_story_input(i, ids, knowledge_root=knowledge_root, assumptions_only=assumptions_only)
            for i in data.get("issues", [])}


def read_one(path, key: str, *, knowledge_root, assumptions_only: bool = False,
             warnings: list | None = None) -> dict:
    data = load_jira(path)
    ids = field_ids(data.get("names") or {})
    for i in data.get("issues", []):
        if i.get("key") == key:
            return to_story_input(i, ids, knowledge_root=knowledge_root, assumptions_only=assumptions_only,
                                  warnings=warnings)
    raise KeyError(f"story {key} not found in {path}")
