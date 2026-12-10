"""Dashboard: totals over all stories, agent activity per generate run, and one row per story.

Built only from summaries the story view already computes (spec Phase1/improvements/dashboard/03) plus the
numeric fields of the run traces (store.trace_runs). Pure: no I/O, no LLM, never raises, never mutates its
input. Wording: "coverage" and "playbook adherence".
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

RUN_ID_FMT = "%Y%m%dT%H%M%SZ"
CURRENT, REPLACED, NO_FILE = "Current file", "Replaced by a later run", "No case file from this run"
STORY_ERROR = "Could not read the saved files"


def _ts(v) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(v))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def _iso(d: datetime | None) -> str | None:
    return d.astimezone(timezone.utc).isoformat(timespec="seconds") if d else None


def _list(v) -> list:
    return v if isinstance(v, list) else []


def _int(v) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) else 0


# ---------------------------------------------------------------- runs
def run_stats(run_id, lines) -> dict:
    """One run's trace lines (only the kept numeric fields) -> time taken, LLM calls, tokens, reviewer calls."""
    out = {"run_id": str(run_id or ""), "started_at": None, "duration_s": None, "llm_calls": 0,
           "failed_attempts": 0, "replayed": 0, "input_tokens": 0, "output_tokens": 0, "reviewer_ok": 0}
    try:
        lines = [x for x in _list(lines) if isinstance(x, dict)]
        try:
            start = datetime.strptime(out["run_id"][:16], RUN_ID_FMT).replace(tzinfo=timezone.utc)
        except ValueError:
            start = next((t for t in (_ts(x.get("ts")) for x in lines) if t), None)
        ends = [t for t in (_ts(x.get("ts")) for x in lines) if t]
        end = max(ends) if ends else None
        out["started_at"] = _iso(start)
        if start and end and end >= start:
            out["duration_s"] = round((end - start).total_seconds())
        live = [x for x in lines if not x.get("replayed")]
        out["replayed"] = len(lines) - len(live)
        out["llm_calls"] = len(live)
        out["failed_attempts"] = sum(1 for x in live if x.get("ok") is False)
        out["input_tokens"] = sum(_int(x.get("input_tokens")) for x in live)
        out["output_tokens"] = sum(_int(x.get("output_tokens")) for x in live)
        out["reviewer_ok"] = sum(1 for x in live if x.get("step") == "reviewer" and x.get("ok") is True)
    except Exception:  # noqa: BLE001 - never break the dashboard for one trace
        pass
    return out


# ---------------------------------------------------------------- one story
def _empty_row(status: dict, questions_open: int) -> dict:
    status = status if isinstance(status, dict) else {}
    return {"key": status.get("key"), "internal_key": status.get("internal_key"), "summary": status.get("summary") or "",
            "status": status.get("status"), "status_text": status.get("status_text"),
            "cases": None, "types_applied": None, "types_total": None, "acs_covered": None, "acs_total": None,
            "gaps": None, "gap_acs": None, "type_gaps": None, "pass_all": None, "with_issues": None,
            "edited_since_review": None, "open_flags": None, "open_questions": _int(questions_open),
            "qmetry_committed": None, "qmetry_changed": None, "last_run": None, "review_missing": False,
            "error": None, "_priorities": {}, "_types": {}, "_applied_types": []}


def story_row(status, data, *, case_states=None, type_summary=None, review_summary=None, questions_open=0,
              runs=None, baseline_count=None, written_count=None) -> dict:
    """One story -> {"row": dashboard row, "runs": [run rows]}. `status` is server.with_status(row)."""
    row = _empty_row(status, questions_open)
    run_rows: list[dict] = []
    try:
        data = data if isinstance(data, dict) else None
        note = str((data or {}).get("note") or "")
        stats = [run_stats(r.get("run_id"), r.get("lines")) for r in _list(runs) if isinstance(r, dict)]
        stats.sort(key=lambda s: s["run_id"], reverse=True)
        current = next((s["run_id"] for s in stats if s["run_id"] and s["run_id"] in note), None) if data else None
        for s in stats:
            r = {"story_key": row["key"], **s, "review_rounds": s["reviewer_ok"], "planned": None, "written": None,
                 "after_review": None}
            if current and s["run_id"] == current:
                r.update(review_rounds=len(_list(data.get("review_rounds"))) or s["reviewer_ok"],
                         planned=len(_list(data.get("outline"))) if data.get("outline") is not None else None,
                         written=written_count, after_review=baseline_count, result=CURRENT)
            else:
                r["result"] = REPLACED if current and s["run_id"] < current else NO_FILE
            run_rows.append(r)
        row["last_run"] = stats[0]["started_at"] if stats else None
        if data is None:
            return {"row": row, "runs": run_rows}

        cases = [c for c in _list(data.get("test_cases")) if isinstance(c, dict)]
        row["cases"] = len(cases)
        row["_priorities"] = dict(Counter(str(c.get("priority") or "") for c in cases))
        states = [v.get("state") for v in (case_states or {}).values() if isinstance(v, dict)]
        row["qmetry_committed"] = sum(1 for s in states if s == "committed")
        row["qmetry_changed"] = sum(1 for s in states if s == "changed")

        ts = type_summary if isinstance(type_summary, dict) else {}
        if ts.get("available"):
            types = [t for t in _list(ts.get("types")) if isinstance(t, dict)]
            row["types_applied"] = _int(ts.get("applied"))
            row["types_total"] = len(types)
            row["type_gaps"] = _int(ts.get("gaps"))
            row["_types"] = {t.get("type"): _int(t.get("count")) for t in types}
            row["_applied_types"] = [t.get("type") for t in types if t.get("applies") is True]
            for o in _list(ts.get("other")):
                if isinstance(o, dict):
                    row["_types"]["Other"] = row["_types"].get("Other", 0) + _int(o.get("count"))

        rs = review_summary if isinstance(review_summary, dict) else {}
        totals, cov = rs.get("totals"), rs.get("coverage")
        if isinstance(cov, dict):
            row["acs_covered"], row["acs_total"] = _int(cov.get("covered")), _int(cov.get("total"))
            row["gap_acs"] = sum(1 for a in _list(cov.get("acs")) if isinstance(a, dict) and a.get("state") == "gap")
        if rs.get("available") is not False and isinstance(totals, dict):
            row["pass_all"], row["with_issues"] = _int(totals.get("pass_all")), _int(totals.get("with_issues"))
            row["edited_since_review"] = _int(totals.get("edited_since_review"))
            row["open_flags"] = len(_list(rs.get("open")))
        else:
            row["review_missing"] = True
        if row["gap_acs"] is not None and row["type_gaps"] is not None:
            row["gaps"] = row["gap_acs"] + row["type_gaps"]
    except Exception:  # noqa: BLE001 - one bad story never breaks the dashboard
        row = {**_empty_row(status, questions_open), "error": STORY_ERROR}
    return {"row": row, "runs": run_rows}


# ---------------------------------------------------------------- all stories
def overall(rows, *, priorities, priority_map=None, flagged_types=(), short=None, usability_note="") -> dict:
    """Sum the story rows. The four story counts always add up to the total."""
    rows = [r for r in _list(rows) if isinstance(r, dict)]
    priority_map, short = priority_map or {}, short or {}
    with_cases = [r for r in rows if r.get("cases") is not None]
    committed = sum(1 for r in with_cases if r.get("status") == "committed")
    stories = {"total": len(rows), "generated": len(with_cases), "committed": committed,
               "draft": len(with_cases) - committed, "not_started": len(rows) - len(with_cases)}

    def total(field, among=with_cases):
        return sum(_int(r.get(field)) for r in among)

    pri = Counter()
    for r in with_cases:
        for k, v in (r.get("_priorities") or {}).items():
            pri[k] += _int(v)
    by_priority = [{"name": p, "label": f"{p} ({priority_map[p]} in QMetry)" if priority_map.get(p) else p,
                    "count": pri.get(p, 0)} for p in priorities]
    other = sum(v for k, v in pri.items() if k not in priorities)
    if other:
        by_priority.append({"name": "Other", "label": "Other", "count": other})

    types = []
    for t in flagged_types:
        types.append({"type": t, "short": short.get(t, t), "count": sum(_int((r.get("_types") or {}).get(t)) for r in rows),
                      "stories_applied": [r.get("key") for r in rows if t in (r.get("_applied_types") or [])]})
    other_t = sum(_int((r.get("_types") or {}).get("Other")) for r in rows)
    if other_t:
        types.append({"type": "Other", "short": "Other", "count": other_t, "stories_applied": []})

    reviewed = [r for r in with_cases if not r.get("review_missing") and r.get("pass_all") is not None]
    return {
        "stories": stories,
        "cases": {"total": total("cases"), "committed": total("qmetry_committed"), "changed": total("qmetry_changed"),
                  "by_priority": by_priority},
        "types": types, "usability_note": usability_note,
        "coverage": {"acs_covered": total("acs_covered"), "acs_total": total("acs_total"),
                     "gap_acs": total("gap_acs"), "gap_types": total("type_gaps")},
        "adherence": {"pass_all": total("pass_all", reviewed), "with_issues": total("with_issues", reviewed),
                      "cases": total("cases", reviewed), "edited_since_review": total("edited_since_review", reviewed),
                      "stories_without_review": sum(1 for r in with_cases if r.get("review_missing"))},
        "open": {"questions": total("open_questions", rows), "review_flags": total("open_flags")},
    }


def public(row: dict) -> dict:
    """The row as the API returns it (private helper fields removed)."""
    return {k: v for k, v in (row or {}).items() if not str(k).startswith("_")}
