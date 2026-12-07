import json
import re
from types import SimpleNamespace

import openpyxl
import pytest

from testcase_gen.agent import export, schemas
from testcase_gen.agent.check_rules import Issue
from testcase_gen.agent.result import StoryResult
from testcase_gen.agent.rules import QMETRY_HEADERS
from testcase_gen.tests.conftest import GOLD_DIR

STORIES = ["AUR-201", "AUR-202", "AUR-203", "AUR-204", "AUR-205"]


def gold(key):
    return json.loads((GOLD_DIR / f"{key}-testcases.json").read_text(encoding="utf-8"))


def result(key):
    return StoryResult.from_testcase_file(gold(key))


def headings(text):
    return {l.strip() for l in text.splitlines() if l.startswith("## ")}


# ---------- JSON

def test_json_roundtrip_aur204(tmp_out):
    p = export.write_json(result("AUR-204"), tmp_out)
    assert p == tmp_out / "AUR-204-testcases.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    assert schemas.validate("test_case_file", d) == []
    assert d["test_cases"] == gold("AUR-204")["test_cases"]
    assert d["acceptance_criteria"] == gold("AUR-204")["acceptance_criteria"]


@pytest.mark.parametrize("key", STORIES)
def test_json_all_gold_valid(tmp_out, key):
    d = json.loads(export.write_json(result(key), tmp_out).read_text(encoding="utf-8"))
    assert schemas.validate("test_case_file", d) == []
    assert d["story"] == key and d["generated"]


def test_json_agent_metadata(tmp_out):
    r = result("AUR-205")
    r.plan = {"ui_types": [{"type": "Smoke", "applies": True, "why": "Always"}], "outline": [{"key": "o1"}]}
    r.ui_map = {"names": {}, "assumptions": [{"id": "SP A1", "text": "t", "source": "page.md"}], "questions": []}
    r.issues = [Issue("coverage", "AC9", "x")]
    r.decisions_applied = ["D-007"]
    r.model = "fake"
    d = json.loads(export.write_json(r, tmp_out).read_text(encoding="utf-8"))
    assert d["ui_type_plan"][0]["type"] == "Smoke" and d["assumptions"][0]["id"] == "SP A1"
    assert d["issues"] == [{"kind": "coverage", "case": "AC9", "detail": "x"}]
    assert d["decisions_applied"] == ["D-007"] and d["model"] == "fake"


# ---------- review

@pytest.mark.parametrize("key", STORIES)
def test_review_headings_superset_of_gold(tmp_out, key):
    p = export.write_review(result(key), tmp_out)
    assert p == tmp_out / f"{key}-review.md"
    got = headings(p.read_text(encoding="utf-8"))
    want = headings((GOLD_DIR / f"{key}-review.md").read_text(encoding="utf-8"))
    assert want <= got, want - got
    assert {"## Page model warnings", "## Questions raised", "## Run metadata"} <= got
    assert "## Changes since last version" not in got


def test_review_summary_row_matches_gold(tmp_out):
    text = export.write_review(result("AUR-201"), tmp_out).read_text(encoding="utf-8")
    g = (GOLD_DIR / "AUR-201-review.md").read_text(encoding="utf-8")
    row = lambda t: re.search(r"^\| \d+ \| \d+ \| .*$", t, re.M).group(0)  # noqa: E731
    # open flags column differs (no flags stored in the gold JSON); the rest is equal
    assert row(text).rsplit("|", 2)[0] == row(g).rsplit("|", 2)[0]
    tc_rows = lambda t: [l for l in t.splitlines() if l.startswith("| AUR-201-TC")]  # noqa: E731
    assert tc_rows(text) == tc_rows(g)


def test_review_agent_sections(tmp_out):
    r = result("AUR-204")
    r.review_rounds = [{"round": 1, "rule_issues": [Issue("labels", "AUR-204-TC01", "x")],
                        "flags": [{"flag": "missing type", "cases": ["AUR-204-TC02"], "fix": "tag it"}],
                        "quality_issues": []},
                       {"round": 2, "rule_issues": [], "flags": [], "quality_issues": []}]
    r.issues = [Issue("ui type", "Responsive", "applies but no case is tagged with it")]
    r.open_flags = [{"flag": "F", "detail": "D", "action": "A"}]
    r.not_written = [{"what": "SSO", "why": "decision 3"}]
    r.warnings = ["page.md: message 'X' not in doc"]
    r.questions = [{"id": "Q1", "source": "story_oq", "text": "Which?"}]
    r.decisions_applied, r.decision_texts = ["D-004"], {"D-004": "No warning."}
    r.changes = {"added": ["AUR-204-TC22"], "removed": []}
    text = export.write_review(r, tmp_out).read_text(encoding="utf-8")
    assert "## Changes since last version" in text
    assert "- Round 1: 1 rule issue(s), 1 reviewer flag(s)" in text
    assert "1 issue(s) left:" in text and "| 1 | F | D | A |" in text
    assert "- SSO: decision 3" in text and "- Q1 (story_oq): Which?" in text
    assert "- D-004: No warning." in text and "page.md: message" in text


# ---------- Excel

@pytest.fixture(scope="module")
def combined(tmp_path_factory):
    p = tmp_path_factory.mktemp("x") / "aurora-testcases.xlsx"
    export.write_xlsx([result(k) for k in STORIES], p)
    return openpyxl.load_workbook(p)


def test_xlsx_combined_layout(combined):
    wb = combined
    assert wb.sheetnames == ["Test Cases", "Summary", "How to use"]
    ws = wb["Test Cases"]
    assert ws.max_row - 3 == 374
    assert [c.value for c in ws[3]] == QMETRY_HEADERS
    assert ws["A1"].value and all(c.value is None for c in ws[2])
    status = QMETRY_HEADERS.index("Status")
    step_no = QMETRY_HEADERS.index("Step No.")
    firsts = [r for r in ws.iter_rows(min_row=4, values_only=True) if r[step_no] == 1]
    assert len(firsts) == 83 and all(r[status] == "New" for r in firsts)


def test_xlsx_matches_gold_workbook(combined):
    g = openpyxl.load_workbook(GOLD_DIR / "aurora-testcases.xlsx")["Test Cases"]
    ws = combined["Test Cases"]
    assert ws.max_row == g.max_row
    for r in range(3, ws.max_row + 1):
        assert [c.value for c in ws[r]] == [c.value for c in g[r]], f"row {r}"


def test_xlsx_per_story_aur201(tmp_out):
    p = export.write_xlsx([result("AUR-201")], tmp_out / "AUR-201-testcases.xlsx")
    ws = openpyxl.load_workbook(p)["Test Cases"]
    step_no = QMETRY_HEADERS.index("Step No.")
    assert sum(1 for r in ws.iter_rows(min_row=4, values_only=True) if r[step_no] == 1) == 29
    assert ws.max_row - 3 == 100


def test_export_all(tmp_out):
    cfg = SimpleNamespace(excel=SimpleNamespace(per_story=True, combined=True, combined_name="all.xlsx"))
    rs = [result("AUR-201"), result("AUR-205")]
    paths = export.export_all(rs, cfg, tmp_out)
    for k in ("AUR-201", "AUR-205"):
        for name in (f"{k}-testcases.json", f"{k}-review.md", f"{k}-testcases.xlsx"):
            assert (tmp_out / k / name) in paths and (tmp_out / k / name).is_file()
    assert (tmp_out / "all.xlsx") in paths
    cfg2 = {"excel": {"per_story": False, "combined": False, "combined_name": "x.xlsx"}}
    out2 = tmp_out / "b"
    paths2 = export.export_all(rs, cfg2, out2)
    assert not any(p.suffix == ".xlsx" for p in paths2) and len(paths2) == 4
