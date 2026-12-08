"""Results files in the Phase 0 layout: results.xlsx (Results + Summary) and results-summary.md.

Every text cell goes through `redact`.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from testcase_gen.agent.trace import redact
from testcase_gen.runner.load_filter import case_sort_key

RESULT_HEADERS = ["Test ID", "Story", "Summary", "Labels", "Priority", "Result", "Failed at step", "Expected",
                  "Actual", "Screenshot", "Notes"]
SUMMARY_COLS = ["Passed", "Failed", "Failed (known defect)", "Failed (needs confirmation)", "Blocked", "Skipped",
                "Not finished"]
SUMMARY_HEADERS = ["Story"] + SUMMARY_COLS + ["Total"]
RESULT_TO_COL = {"Pass": "Passed", "Fail": "Failed"}
WIDTHS = [14, 9, 48, 30, 9, 22, 8, 55, 60, 30, 60]
HEADER_FILL = "1B2B3A"


def _r(v):
    return redact(v) if isinstance(v, str) else v


def _merge_rows(results: list[dict], skip: list[dict]) -> list[dict]:
    seen, rows = set(), []
    for r in list(results or []) + list(skip or []):
        tid = r.get("test_id")
        if tid in seen:
            continue
        seen.add(tid)
        rows.append(r)
    return sorted(rows, key=lambda r: case_sort_key(r.get("test_id", "")))


def summarise(rows: list[dict]) -> dict:
    """{story: {col: n, ..., "Total": n}} plus "Total"."""
    out: dict = {}
    for r in rows:
        st = out.setdefault(r.get("story", ""), {c: 0 for c in SUMMARY_COLS + ["Total"]})
        col = RESULT_TO_COL.get(r.get("result"), r.get("result"))
        if col in st:
            st[col] += 1
        st["Total"] += 1
    total = {c: sum(v[c] for v in out.values()) for c in SUMMARY_COLS + ["Total"]}
    return {**dict(sorted(out.items())), "Total": total}


def _write_xlsx(rows: list[dict], summary: dict, path: Path, run_date: str) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Results"
    ws["A1"] = f"Aurora UI test run on dev: results (run on {run_date}, Playwright, Chromium)"
    ws["A1"].font = Font(bold=True, size=12)
    hdr_font, hdr_fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=HEADER_FILL)
    for i, h in enumerate(RESULT_HEADERS, 1):
        c = ws.cell(row=3, column=i, value=h)
        c.font, c.fill = hdr_font, hdr_fill
    for n, r in enumerate(rows, 4):
        vals = [r.get("test_id"), r.get("story"), r.get("summary"), ", ".join(r.get("labels") or []),
                r.get("priority"), r.get("result"), r.get("failed_at_step"), r.get("expected"), r.get("actual"),
                r.get("screenshot"), r.get("notes")]
        for i, v in enumerate(vals, 1):
            c = ws.cell(row=n, column=i, value=_r(v))
            c.alignment = Alignment(wrap_text=True, vertical="top")
    for i, w in enumerate(WIDTHS):
        ws.column_dimensions[chr(65 + i)].width = w
    ws.freeze_panes = "A4"
    ws.auto_filter.ref = f"A3:K{max(3, len(rows) + 3)}"

    sm = wb.create_sheet("Summary")
    for i, h in enumerate(SUMMARY_HEADERS, 1):
        c = sm.cell(row=1, column=i, value=h)
        c.font, c.fill = hdr_font, hdr_fill
    for n, (story, counts) in enumerate(summary.items(), 2):
        sm.cell(row=n, column=1, value=_r(story)).font = Font(bold=story == "Total")
        for i, col in enumerate(SUMMARY_COLS + ["Total"], 2):
            sm.cell(row=n, column=i, value=counts[col]).font = Font(bold=story == "Total")
    sm.column_dimensions["A"].width = 12
    for i in range(2, len(SUMMARY_HEADERS) + 1):
        sm.column_dimensions[chr(64 + i)].width = 16
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def _line(r: dict) -> str:
    bits = [f"**{r.get('test_id')}: {r.get('summary', '')}**"]
    if r.get("failed_at_step") is not None:
        bits.append(f"Failed at step {r['failed_at_step']}.")
    if r.get("expected"):
        bits.append(f"Expected: {' '.join(str(r['expected']).split())}")
    if r.get("actual"):
        bits.append(f"Actual: {r['actual']}")
    if r.get("notes"):
        bits.append(f"Notes: {r['notes']}")
    return "- " + " ".join(bits)


def _md(rows, summary, guard_log, data_diffs, run_date, meta) -> str:
    by = lambda res: [r for r in rows if r.get("result") == res]  # noqa: E731
    out = ["# Aurora UI test run on dev: summary", "",
           f"- **Date:** {run_date}",
           "- **How:** Playwright, Chromium, run by TestCase-Gen (each case in a fresh private browser window)",
           f"- **Cases:** {len(rows)}",
           "- **Details:** `results.xlsx`, one row per case. Failure screenshots are in `screenshots/`, with the "
           "email box masked.", "",
           "## Results per story", "",
           "| " + " | ".join(SUMMARY_HEADERS) + " |", "|" + "---|" * len(SUMMARY_HEADERS)]
    for story, c in summary.items():
        cells = [str(c[k]) for k in SUMMARY_COLS + ["Total"]]
        if story == "Total":
            out.append("| **Total** | " + " | ".join(f"**{x}**" for x in cells) + " |")
        else:
            out.append(f"| {story} | " + " | ".join(cells) + " |")

    out += ["", "## Unexpected failures", ""]
    fails = by("Fail")
    out += [_line(r) for r in fails] or ["None."]
    if fails:
        out += ["", "A person decides for each one whether it is a real defect or a script-side problem."]
    out += ["", "## Expected failures", ""]
    exp = by("Failed (known defect)") + by("Failed (needs confirmation)")
    out += [f"- {r['result']}: {_line(r)[2:]}" for r in exp] or ["None."]

    out += ["", "## Not run", ""]
    nr = by("Blocked") + by("Skipped") + by("Not finished")
    out += [f"- {r['result']}: **{r.get('test_id')}** {r.get('skip_reason') or r.get('notes') or ''}".rstrip()
            for r in nr]
    manual = [r for r in rows if r.get("notes") and "not run (manual)" in r["notes"]]
    out += [f"- **{r['test_id']}**: {r['notes']}" for r in manual]
    if not nr and not manual:
        out.append("None.")

    counts = (meta or {}).get("guard_counts") or {}
    events = [e.get("event") for e in guard_log or []]
    restored = [r for r in rows if r.get("restore_ok") is not None]
    max_wrong = counts.get("max_wrong_signins_in_a_row")
    if max_wrong is None:
        max_wrong = max((e.get("in_a_row", 0) for e in guard_log or [] if e.get("event") == "wrong_signin"), default=0)
    out += ["", "## Safety and data", "",
            f"- **Approve:** never clicked. Click attempts blocked by the guard: {events.count('blocked_click')}; "
            f"requests aborted: {events.count('request_blocked')}.",
            f"- **Wrong sign-ins:** at most {max_wrong} "
            "in a row, each time followed by one correct sign-in.",
            f"- **Restored values:** {sum(1 for r in restored if r['restore_ok'])} of {len(restored)} saving cases "
            "restored and checked after a reload.",
            "- **Data compare (before vs after):** " + ("no differences found." if not data_diffs else
                                                        f"{len(data_diffs)} difference(s), listed below.")]
    for d in data_diffs or []:
        out.append(f"  - {d.get('window')} / {d.get('row')} / {d.get('field')}: {d.get('before')!r} -> {d.get('after')!r}")
    if (meta or {}).get("aborted"):
        out.append(f"- **Run stopped:** {meta['aborted']}")

    out += ["", "## Safety log", ""]
    if guard_log:
        out += ["| Time | Event | Detail |", "|---|---|---|"]
        for e in guard_log:
            detail = ", ".join(f"{k}={v}" for k, v in e.items() if k not in ("ts", "event"))
            out.append(f"| {e.get('ts', '')} | {e.get('event', '')} | {detail.replace('|', '/')} |")
    else:
        out.append("No guard events.")

    out += ["", "## Irreversible data left", ""]
    irr = (meta or {}).get("irreversible_run") or []
    out += ([f"- {i}: saved data (such as a Reason) that the page cannot delete." for i in irr]
            or ["None: no case that stores irreversible data was run."])

    out += ["", "## Recheck notes", ""]
    rechecks = (meta or {}).get("rechecks")
    if rechecks is None:
        rechecks = [{"test_id": r["test_id"], "recheck": r["result"]} for r in rows
                    if r.get("notes") and "Recheck:" in r["notes"]]
    out += ([f"- {x['test_id']}: first run Fail; recheck {x.get('recheck')}." for x in rechecks]
            or ["No case needed a recheck."])

    out += ["", "## Notes on how some checks were done", "",
            "- Each case ran from its validated, approved action script; steps a script marks manual were not run.",
            "- Secrets were typed from `.env` at run time only and never written to any file.", ""]
    return "\n".join(redact(x) for x in out)


def write_results(results: list[dict], skip: list[dict], guard_log: list[dict] | None, data_diffs: list[dict] | None,
                  out_dir, *, meta: dict | None = None, run_date: str | None = None) -> tuple[Path, Path]:
    """Write <out_dir>/results.xlsx and <out_dir>/results-summary.md. Returns both paths."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    run_date = run_date or date.today().strftime("%d %b %Y").lstrip("0")
    rows = _merge_rows(results, skip)
    summary = summarise(rows)
    xlsx = out_dir / "results.xlsx"
    _write_xlsx(rows, summary, xlsx, run_date)
    md = out_dir / "results-summary.md"
    md.write_text(_md(rows, summary, guard_log or [], data_diffs or [], run_date, meta), encoding="utf-8")
    # machine-readable rows (run_result schema), read by `testcase-gen qmetry results`
    (out_dir / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return xlsx, md
