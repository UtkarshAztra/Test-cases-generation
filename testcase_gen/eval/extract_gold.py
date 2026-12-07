"""Extract Phase 0 PAGE_MODEL / UI_TYPES / ACS / FLAGS from s201..s205 into JSON.

Page-model messages are normalised to [{"text","where","source"}]; each field
`error` also becomes a message with where="field:<name>".
Usage: python -m testcase_gen.eval.extract_gold
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "My_docs" / "testcase-gen-agent" / "scripts"
OUT = Path(__file__).resolve().parent / "gold"
MODULES = ["s201", "s202", "s203", "s204", "s205"]


def normalise_page_model(pm: dict) -> dict:
    pm = json.loads(json.dumps(pm))
    msgs = []
    for m in pm.get("messages") or []:
        msgs.append(m if isinstance(m, dict) else {"text": str(m), "where": "page", "source": "phase0"})
    for f in pm.get("fields") or []:
        if f.get("error"):
            msgs.append({"text": f["error"], "where": f"field:{f['name']}", "source": "phase0"})
    pm["messages"] = msgs
    pm.setdefault("other_elements", [])
    pm.setdefault("figma", [])
    pm.setdefault("actions", [])
    pm.setdefault("fields", [])
    return pm


def load_modules():
    sys.path.insert(0, str(SCRIPTS))
    try:
        return [importlib.import_module(m) for m in MODULES]
    finally:
        sys.path.pop(0)


def extract() -> dict:
    mods = load_modules()
    page_models, ui_types, acs, flags = {}, {}, {}, {}
    for m in mods:
        page_models[m.KEY] = normalise_page_model(m.PAGE_MODEL)
        ui_types[m.KEY] = [{"type": t[0], "applies": bool(t[1]), "why": t[2]} for t in m.UI_TYPES]
        acs[m.KEY] = dict(m.ACS)
        flags[m.KEY] = json.loads(json.dumps(getattr(m, "FLAGS", []), default=str))
    return {"page_models": page_models, "ui_types": ui_types, "acs": acs, "flags": flags}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    data = extract()
    for name, obj in data.items():
        (OUT / f"{name}.json").write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
    print({k: len(v) for k, v in data.items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
