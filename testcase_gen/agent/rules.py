"""Fixed rules carried over from Phase 0 (playbook section 4, build.py, common.py)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

UI_TYPES = [
    "Smoke",
    "Functional (UI behaviour)",
    "Form validation",
    "Negative input",
    "Boundary value",
    "Equivalence partitioning",
    "UI flow",
    "UI states and messages",
    "Visual / layout",
    "Accessibility",
    "Responsive",
    "Cross-browser",
    "Display formats / localization",
    "Usability",
]
FLAGGED_UI_TYPES = UI_TYPES[:13]          # Usability is a checklist, never flagged
ALWAYS_APPLY = ["Smoke", "Accessibility"]

OUT_OF_SCOPE = [
    "Security", "Integration", "Backend", "API", "Performance", "Load",
    "Regression", "Sanity", "Data-driven", "Exploratory", "UAT",
]

# common.py QUALITY_BANNED (whole word, case-insensitive)
QUALITY_BANNED = ["works", "correctly", "properly", "as expected", "appropriate", "should work"]

# status / run label -> text the description must contain
RUN_LABELS = {
    "known-defect": "Known defect",
    "needs-confirmation": "not a confirmed defect",
    "blocked": "can run only when",
    "not-repeatable": "Fresh recommendation data",
    "run-last": "RUN LAST",
}

DESCRIPTION_PARTS = ["Goal:", "Preconditions:", "Acceptance criteria covered:", "Assumptions:"]

ALLOWED_VERBS = [
    "goto", "click", "fill", "press", "select", "check", "uncheck", "wait_for_text", "expect_text",
    "expect_visible", "expect_disabled", "note_value", "restore_value", "set_viewport", "throttle", "reload",
]

PRIORITIES = ["Critical", "High", "Medium", "Low"]

RESULTS = ["Pass", "Fail", "Failed (known defect)", "Failed (needs confirmation)", "Blocked", "Skipped",
           "Not finished"]

QMETRY_HEADERS = [
    "Summary", "Description", "Priority", "Status", "Labels", "Owner", "Test Case Category",
    "Estimated Time (In Minutes)", "Module", "Requirement ID", "Step No.", "Step Description", "Input Data",
    "Expected Outcome",
]

# Gold names for UI types differ slightly in places; map them onto UI_TYPES.
UI_TYPE_ALIASES = {
    "visual / layout (incl. figma)": "Visual / layout",
    "visual / layout (incl. figma match)": "Visual / layout",
    "visual/layout": "Visual / layout",
    "functional": "Functional (UI behaviour)",
    "display formats": "Display formats / localization",
    "localization": "Display formats / localization",
}


def normalise_ui_type(name: str) -> str:
    n = (name or "").strip()
    for t in UI_TYPES:
        if n.lower() == t.lower():
            return t
    return UI_TYPE_ALIASES.get(n.lower(), n)


SETTINGS_PATH = Path(__file__).resolve().parents[1] / "config" / "qmetry_settings.json"


@lru_cache(maxsize=4)
def load_settings(path: str | None = None) -> dict:
    """QMetry settings flattened to the lists the checks need."""
    raw = json.loads(Path(path or SETTINGS_PATH).read_text(encoding="utf-8"))
    labels = raw.get("labels", {})
    vals = lambda key: [x["value"] if isinstance(x, dict) else x for x in labels.get(key, [])]  # noqa: E731
    modules = []
    for u in raw.get("userDefinedFields", []):
        if u.get("name") == "Module":
            modules = list(u.get("options", []))
    return {
        "page_labels": vals("pages"),
        "type_labels": vals("testTypes"),
        "run_labels": vals("statusAndRun"),
        "categories": list(raw.get("testCaseCategoryUsed") or raw.get("testCaseCategory") or []),
        "priorities": [p["value"] if isinstance(p, dict) else p for p in raw.get("priority", [])] or PRIORITIES,
        "modules": modules,
        "headers": raw.get("importHeaders") or QMETRY_HEADERS,
        "raw": raw,
    }


def all_labels(settings: dict) -> set[str]:
    return set(settings["page_labels"]) | set(settings["type_labels"]) | set(settings["run_labels"])
