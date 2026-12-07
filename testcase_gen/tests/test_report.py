import re

import openpyxl

from testcase_gen.agent.trace import clear_secrets, register_secret
from testcase_gen.runner.report import write_results
from testcase_gen.tests.conftest import MY_DOCS

P0 = MY_DOCS / "testcase-gen-agent" / "test-results"


def _row(tid, result, **kw):
    return {"test_id": tid, "story": tid.rsplit("-TC", 1)[0], "summary": f"s {tid}", "labels": ["login"],
            "priority": "High", "result": result, "failed_at_step": None, "expected": None, "actual": None,
            "screenshot": None, "notes": None, "skip_reason": None, "restore_ok": None, **kw}


def _phase0_rows():
    ws = openpyxl.load_workbook(P0 / "results.xlsx")["Results"]
    out = []
    for r in ws.iter_rows(min_row=4, values_only=True):
        if not r[0]:
            continue
        res = r[5].replace("Fail (", "Failed (")
        out.append(_row(r[0], res, summary=r[2], labels=(r[3] or "").split(", "), priority=r[4],
                        failed_at_step=int(r[6]) if r[6] else None, expected=r[7], actual=r[8], screenshot=r[9],
                        notes=r[10]))
    return out


def test_headers_match_phase0(tmp_out):
    xlsx, md = write_results([_row("AUR-201-TC01", "Pass")], [], [], [], tmp_out)
    mine, p0 = openpyxl.load_workbook(xlsx), openpyxl.load_workbook(P0 / "results.xlsx")
    assert mine.sheetnames[:2] == ["Results", "Summary"]
    hdr = lambda ws, row: [c.value for c in ws[row]]  # noqa: E731
    assert hdr(mine["Results"], 3) == hdr(p0["Results"], 3)
    assert hdr(mine["Summary"], 1) == hdr(p0["Summary"], 1)
    heads = lambda t: {l.strip() for l in t.splitlines() if l.startswith("## ")}  # noqa: E731
    assert heads((P0 / "results-summary.md").read_text(encoding="utf-8")) <= heads(md.read_text(encoding="utf-8"))
    assert {"## Safety log", "## Irreversible data left", "## Recheck notes"} <= heads(md.read_text(encoding="utf-8"))


def test_phase0_totals_reproduced(tmp_out):
    rows = _phase0_rows()
    results = [r for r in rows if r["result"] not in ("Blocked", "Skipped")]
    skip = [r for r in rows if r["result"] in ("Blocked", "Skipped")]
    xlsx, md = write_results(results, skip, [], [], tmp_out)
    sm = openpyxl.load_workbook(xlsx)["Summary"]
    p0 = openpyxl.load_workbook(P0 / "results.xlsx")["Summary"]
    assert [[c.value for c in r] for r in sm.iter_rows()] == [[c.value for c in r] for r in p0.iter_rows()]
    ws = openpyxl.load_workbook(xlsx)["Results"]
    assert ws.max_row == 3 + 83 and ws.freeze_panes == "A4"
    text = md.read_text(encoding="utf-8")
    assert "| **Total** | **61** | **2** | **10** | **1** | **3** | **6** | **0** | **83** |" in text
    assert "AUR-201-TC10" in text.split("## Unexpected failures")[1].split("## Expected failures")[0]


def test_everything_redacted(tmp_out):
    register_secret("TEST_PASSWORD", "Very-Secret-Pw-9")
    try:
        results = [_row("AUR-201-TC11", "Fail", failed_at_step=2, actual="typed Very-Secret-Pw-9 for jane@corp.io",
                        notes="Recheck: Fail.")]
        log = [{"ts": "t", "event": "blocked_click", "name": "Approve"}]
        xlsx, md = write_results(results, [], log, [{"window": "Plan window", "row": "SKU-A", "field": "Override",
                                                     "before": "5", "after": "6"}], tmp_out,
                                 meta={"irreversible_run": ["AUR-204-TC05"], "rechecks": [
                                     {"test_id": "AUR-201-TC11", "first": "Fail", "recheck": "Fail"}]})
        ws = openpyxl.load_workbook(xlsx)["Results"]
        blob = " ".join(str(c.value) for row in ws.iter_rows() for c in row) + md.read_text(encoding="utf-8")
        assert "Very-Secret-Pw-9" not in blob and "jane@corp.io" not in blob
        assert "[REDACTED:TEST_PASSWORD]" in blob and "[EMAIL]" in blob
        text = md.read_text(encoding="utf-8")
        assert "blocked_click" in text and "AUR-204-TC05" in text and "1 difference(s)" in text
        assert re.search(r"AUR-201-TC11: first run Fail; recheck Fail", text)
    finally:
        clear_secrets()
