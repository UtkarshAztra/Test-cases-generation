import openpyxl

from testcase_gen.eval import phase0_run_compare as C
from testcase_gen.tests.conftest import MY_DOCS

P0 = MY_DOCS / "testcase-gen-agent" / "test-results" / "results.xlsx"


def test_phase0_with_itself(tmp_path):
    res = C.compare(P0, P0)
    assert res["match"] and res["differences"] == []
    t = res["totals"]["phase0"]
    assert [t[k] for k in ("Pass", "Fail", "Failed (known defect)", "Failed (needs confirmation)", "Blocked",
                           "Skipped")] == [61, 2, 10, 1, 3, 6]
    assert C.main([str(P0), str(P0), "--md", str(tmp_path / "d.md")]) == 0
    assert "| Pass | 61 | 61 |" in (tmp_path / "d.md").read_text(encoding="utf-8")


def test_detects_difference(tmp_path):
    wb = openpyxl.load_workbook(P0)
    ws = wb["Results"]
    for row in ws.iter_rows(min_row=4):
        if row[0].value == "AUR-201-TC10":
            row[5].value = "Failed (known defect)"
    p = tmp_path / "agent.xlsx"
    wb.save(p)
    res = C.compare(p, P0)
    assert res["differences"] == [{"test_id": "AUR-201-TC10", "phase0": "Fail", "agent": "Failed (known defect)"}]
    assert C.main([str(p), str(P0)]) == 1


def test_normalise():
    assert C.normalise_result("Fail (known defect)") == "Failed (known defect)"
    assert C.normalise_result(" pass ") == "Pass"
