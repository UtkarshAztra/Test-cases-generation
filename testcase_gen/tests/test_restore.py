"""Snapshot / restore tests against the local fixture site (127.0.0.1 only)."""
import json

import pytest

from testcase_gen.agent.config import load_config
from testcase_gen.runner import restore as R
from testcase_gen.runner.guard import Guard
from testcase_gen.tests.fixtures.site.server import serve

pw_sync = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def site():
    with serve() as (url, s):
        yield url, s


@pytest.fixture(scope="module")
def browser():
    with pw_sync.sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        yield b
        b.close()


@pytest.fixture
def page(site, browser):
    url, s = site
    s.reset()
    ctx = browser.new_context()
    cfg = load_config().with_overrides({"run": {"allowed_hosts": ["127.0.0.1"]}})
    g = Guard(cfg, ctx).install()
    p = ctx.new_page()
    p.goto(url + "/supply")
    p.get_by_role("cell", name="SKU-A").wait_for()
    yield p, s, g
    assert s.approve_count == 0
    ctx.close()


def _change_and_save(p, key, value):
    R.write_field(R.find_row(p, key), "Override", value)
    p.get_by_role("button", name="Save").click()
    p.get_by_role("button", name="Save", exact=True).wait_for()
    R.select_window(p, "Plan window")


def test_snapshot(page, tmp_out):
    p, s, g = page
    snap = R.snapshot(p, None, out_path=tmp_out / "results" / "snapshot-before.json")
    assert snap["Plan window"]["SKU-A"] == {"Override": "5", "Reason": "", "Ignore": False}
    assert snap["Flex window"]["SKU-F1"]["Ignore"] is True
    saved = json.loads((tmp_out / "results" / "snapshot-before.json").read_text(encoding="utf-8"))
    assert saved["windows"] == snap
    assert R.final_compare(snap, R.snapshot(p, None)) == []


def test_restore_ok(page):
    p, s, g = page
    before = R.snapshot(p, None)
    nb = R.NoteBook()
    nb.note("TC1", "A", "Override", R.read_field(R.find_row(p, "SKU-A"), "Override"), "SKU-A", "Plan window")
    _change_and_save(p, "SKU-A", "150")
    assert s.state["rows"]["plan"][0]["override"] == 150
    assert R.restore_and_verify(p, nb, case="TC1", guard=g) is True
    assert s.state["rows"]["plan"][0]["override"] == 5
    assert len(nb) == 0
    assert R.final_compare(before, R.snapshot(p, None)) == []


def test_restore_detects_silent_save_failure(page):
    p, s, g = page
    nb = R.NoteBook()
    nb.note("TC1", "A", "Override", "5", "SKU-A", "Plan window")
    _change_and_save(p, "SKU-A", "150")
    s.state["fault"] = "silent"
    assert R.restore_and_verify(p, nb, case="TC1", guard=g) is False
    assert nb.last_mismatches and nb.last_mismatches[0]["after"] == "150"
    assert len(nb) == 1                      # kept for a manual restore


def test_final_compare():
    a = {"Plan window": {"SKU-A": {"Override": "5", "Ignore": False}}}
    assert R.final_compare(a, json.loads(json.dumps(a))) == []
    b = {"Plan window": {"SKU-A": {"Override": "6", "Ignore": False}, "SKU-Z": {"Override": "1"}}}
    d = R.final_compare(a, b)
    assert {"window": "Plan window", "row": "SKU-A", "field": "Override", "before": "5", "after": "6"} in d
    assert any(x["row"] == "SKU-Z" for x in d) and len(d) == 2


def test_notebook():
    nb = R.NoteBook()
    nb.note("C1", "A", "Override", "5", "SKU-A")
    nb.note("C1", "A", "Override", "6", "SKU-A")     # same name re-noted -> replaced
    nb.note("C2", "B", "Ignore", True, "SKU-B", kind="checked")
    assert len(nb) == 2 and nb.get("A")["value"] == "6"
    nb.clear("C1")
    assert [e["case"] for e in nb.entries] == ["C2"]
    nb.clear()
    assert len(nb) == 0
