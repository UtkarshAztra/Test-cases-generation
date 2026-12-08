"""Story status for the left list and the detail view (one function, so both always agree)."""
from __future__ import annotations

from . import push, store

ORDER = ("generating", "committing", "needs_input", "failed", "draft", "committed", "none")


def _after(a: str | None, b: str | None) -> bool:
    return bool(a and b and str(a) > str(b))


def story_status(cfg, row: dict, job: dict | None = None, last: dict | None = None) -> dict:
    """row = a stories.py row. job = the active job (if any). last = the last finished job state."""
    key = row["internal_key"]
    data = store.load_testcases(cfg, key)
    cases = (data or {}).get("test_cases") or []
    states = push.case_states(cfg, key, cases) if cases else {}
    uncommitted = sum(1 for s in states.values() if s["state"] != "committed")
    changed = sum(1 for s in states.values() if s["state"] == "changed")
    saved = ((data or {}).get("ui") or {}).get("saved_at") or (data or {}).get("generated")
    stale = bool(cases) and _after(row.get("jira_updated"), saved)
    n = len(cases)
    if job and job.get("state") in ("queued", "running"):
        st, text = ("committing", "Committing…") if job.get("kind") == "commit" else ("generating", "Generating…")
        if job.get("kind") != "commit" and job.get("step_label"):
            text = f"Generating… {job['step_label']}"
    elif row.get("input_stop") and not cases:
        st, text = "needs_input", "Needs input"
    elif last and last.get("kind") == "generate" and last.get("state") in ("failed", "stopped") and not cases:
        st, text = ("needs_input", "Needs input") if last["state"] == "stopped" else ("failed", "Failed")
    elif not cases:
        st, text = "none", "No test cases"
    elif uncommitted:
        st = "draft"
        text = f"Draft ({n} case{'s' if n != 1 else ''})"
        if changed and changed == uncommitted:
            text = f"Draft ({changed} changed)"
    else:
        st, text = "committed", "Committed"
    return {"status": st, "status_text": text, "case_count": n, "uncommitted": uncommitted, "stale": stale}
