"""Load `*-testcases.json` files and split them into a run list and a skip list.

Filter rules (applied in this order, spec 04 §2 step 2):
  1. `blocked` label                       -> Blocked  ("blocked: data missing")
  2. `not-repeatable` label                -> Skipped  ("not-repeatable: Approve")
  3. wrong_signins > run.max_wrong_signins -> Skipped  ("needs N wrong sign-ins; limit is M"), unless allow_lockout
  4. irreversible                          -> Skipped  ("irreversible: stores Reason"), unless include_irreversible
`run-last` cases go to the end of the run list; the rest keep story and ID order.
Skip entries are `run_result`-shaped dicts.
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

RUN_FIELDS = ("saves_data", "irreversible", "wrong_signins", "known_defect_expect")


def case_sort_key(case_or_id) -> tuple:
    """Story then numeric TC order (AUR-201-TC2 < AUR-201-TC10)."""
    cid = case_or_id if isinstance(case_or_id, str) else case_or_id.get("id", "")
    parts = re.split(r"(\d+)", cid)
    return tuple(int(p) if p.isdigit() else p for p in parts)


def _expand(paths) -> list[Path]:
    if isinstance(paths, (str, Path)):
        paths = [paths]
    out: list[Path] = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            out.extend(sorted(p.glob("*-testcases.json")))
        else:
            out.append(p)
    return out


def _load_run_fields(run_fields) -> dict:
    if run_fields is None:
        return {}
    if isinstance(run_fields, (str, Path)):
        run_fields = json.loads(Path(run_fields).read_text(encoding="utf-8"))
    return {k: v for k, v in run_fields.items() if not k.startswith("_")}


def load_cases(paths, run_fields=None) -> list[dict]:
    """Read one or more case files (or folders of them). Each case gets `story` and `page_model`.

    `run_fields` (dict or JSON path) maps case ID -> extra run fields (wrong_signins, irreversible,
    saves_data, known_defect_expect) for inputs that lack them (Phase 0 gold JSON).
    """
    overlay = _load_run_fields(run_fields)
    cases: list[dict] = []
    for f in _expand(paths):
        data = json.loads(Path(f).read_text(encoding="utf-8"))
        story = data.get("story") or Path(f).name.split("-testcases")[0]
        page_model = data.get("page_model") or {}
        for tc in data.get("test_cases", []):
            c = copy.deepcopy(tc)
            c["story"] = story
            c["page_model"] = page_model
            for k, v in (overlay.get(c.get("id")) or {}).items():
                c[k] = v
            cases.append(c)
    return cases


def skip_entry(case: dict, result: str, reason: str, notes: str | None = None) -> dict:
    return {
        "test_id": case.get("id", ""),
        "story": case.get("story", ""),
        "summary": case.get("summary", ""),
        "labels": list(case.get("labels") or []),
        "priority": case.get("priority", ""),
        "result": result,
        "failed_at_step": None,
        "expected": None,
        "actual": None,
        "screenshot": None,
        "notes": notes or reason,
        "skip_reason": reason,
        "restore_ok": None,
    }


def _flag(cfg, name: str, default):
    try:
        return getattr(cfg.run, name)
    except AttributeError:
        return default


def filter_cases(cases: list[dict], cfg, *, include_irreversible: bool = False,
                 allow_lockout: bool = False) -> tuple[list[dict], list[dict]]:
    max_wrong = int(_flag(cfg, "max_wrong_signins", 4))
    include_irreversible = include_irreversible or bool(_flag(cfg, "include_irreversible", False))
    run, last, skip = [], [], []
    for c in sorted(cases, key=case_sort_key):
        labels = set(c.get("labels") or [])
        wrong = int(c.get("wrong_signins") or 0)
        if "blocked" in labels:
            skip.append(skip_entry(c, "Blocked", "blocked: data missing",
                                   "Labelled blocked: this case can run only when the dev data has what it needs."))
        elif "not-repeatable" in labels:
            skip.append(skip_entry(c, "Skipped", "not-repeatable: Approve",
                                   "Labelled not-repeatable (Approve case): not run; Approve is never clicked."))
        elif wrong > max_wrong and not allow_lockout:
            skip.append(skip_entry(c, "Skipped", f"needs {wrong} wrong sign-ins; limit is {max_wrong}",
                                   f"Skipped: the case needs {wrong} wrong sign-ins in a row, and the run rules "
                                   f"allow at most {max_wrong}."))
        elif c.get("irreversible") and not include_irreversible:
            skip.append(skip_entry(c, "Skipped", "irreversible: stores Reason",
                                   "Skipped: the case stores data that cannot be removed from the page "
                                   "(use --include-irreversible)."))
        elif "run-last" in labels:
            last.append(c)
        else:
            run.append(c)
    return run + last, skip
