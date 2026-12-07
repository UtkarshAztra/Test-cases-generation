"""Step 2: page model builder (LLM) + verbatim message check (code)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from testcase_gen.agent.knowledge import Knowledge
from testcase_gen.agent.llm import render

GOLD_DIR = Path(__file__).resolve().parents[1] / "eval" / "gold"
_QUOTES = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'", "–": "-", "—": "-",
                         "…": "...", " ": " "})


def norm(s: str) -> str:
    s = (s or "").translate(_QUOTES)
    s = s.replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", s).strip().lower()


def _strip_outer_quotes(s: str) -> str:
    s = s.strip()
    return s[1:-1] if len(s) > 1 and s[0] == s[-1] and s[0] in "\"'" else s


def _found(text: str, sources_norm: list[str]) -> bool:
    t = norm(_strip_outer_quotes(text))
    if not t:
        return True
    if any(t in s for s in sources_norm):
        return True
    # a trailing "(comment)" is an annotation, not part of the on-screen text
    bare = re.sub(r"\s*\([^()]*\)\s*$", "", t)
    if bare != t and bare and any(bare in s for s in sources_norm):
        return True
    # messages with placeholders ("Failed to save X of Y change(s): <SKU names>"): every literal chunk must appear
    chunks = [c.strip() for c in re.split(r"<[^>]+>|\b[xyn]\b|\.\.\.|…", t) if len(c.strip()) >= 4]
    return bool(chunks) and all(any(c in s for s in sources_norm) for c in chunks)


def verify_messages(model: dict, sources: list[str]) -> list[str]:
    """Every message text / field error must occur verbatim (normalised) in a source;
    every field name must occur in a source. Returns warnings (also appended to the model)."""
    src = [norm(s) for s in sources if s]
    warnings = []
    for m in model.get("messages", []):
        if not _found(m.get("text", ""), src):
            warnings.append(f"message not found verbatim in sources: {m.get('text')!r}")
    for f in model.get("fields", []):
        if f.get("error") and not _found(f["error"], src):
            warnings.append(f"field {f.get('name')!r} error not found verbatim in sources: {f['error']!r}")
        if f.get("name") and not _found(f["name"], src):
            warnings.append(f"field name not found in sources: {f['name']!r}")
    model.setdefault("warnings", [])
    for w in warnings:
        if w not in model["warnings"]:
            model["warnings"].append(w)
    return warnings


def _example_for(story_key: str) -> dict:
    gold = json.loads((GOLD_DIR / "page_models.json").read_text(encoding="utf-8"))
    ex_key = "AUR-204" if story_key == "AUR-201" else "AUR-201"
    ex = gold.get(ex_key) or next(iter(gold.values()))
    return dict(ex, warnings=[])


def context(story: dict, kn: Knowledge) -> dict:
    label = story["page_labels"][0]
    pd = kn.page_doc(label)
    acs_text = " ".join(a["text"] for a in story.get("acceptance_criteria", []))
    return {
        "story_key": story["key"],
        "story": story,
        "page_label": label,
        "page_doc": pd.text,
        "ui_patterns": kn.ui_patterns_for(pd),
        "test_data": kn.test_data_for(label),
        "requirements": kn.requirements_for(story["key"], acs_text) or "(none referenced)",
        "screens": ", ".join(kn.screens(label)) or "(none)",
        "example": _example_for(story["key"]),
    }


def sources_for(story: dict, kn: Knowledge) -> list[str]:
    label = story["page_labels"][0]
    pd = kn.page_doc(label)
    return [pd.text, kn.ui_common("ui-patterns"), kn.ui_common("test-data"), kn.ui_common("glossary"),
            json.dumps(story, ensure_ascii=False)]


def build_page_model(story: dict, client, kn: Knowledge) -> dict:
    ctx = context(story, kn)
    model = client.complete_json("page_model", render("page_model", ctx), "page_model")
    model["story"] = story["key"]
    model.setdefault("figma", story.get("figma") or [])
    verify_messages(model, sources_for(story, kn))
    return model
