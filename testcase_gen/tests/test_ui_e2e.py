"""Headless browser tests of the real UI page against the real server, wired to fakes only."""
import re
import socket
import threading
import time
from pathlib import Path

import pytest

from testcase_gen.agent.trace import clear_secrets
from testcase_gen.tests.conftest import REPO
from testcase_gen.tests.ui_fake_server import World, kan_issues, set_env

pw = pytest.importorskip("playwright.sync_api")
SHOTS = REPO / "out" / "_ui" / "e2e"


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class Served:
    def __init__(self, world):
        import uvicorn
        self.world = world
        self.port = _free_port()
        self.server = uvicorn.Server(uvicorn.Config(world.app, host="127.0.0.1", port=self.port, log_level="warning"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        t = time.time()
        while not self.server.started:
            if time.time() - t > 15:
                raise RuntimeError("server did not start")
            time.sleep(0.05)
        self.url = f"http://127.0.0.1:{self.port}/"

    def stop(self):
        self.server.should_exit = True
        self.thread.join(5)


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"chromium not installed: {e}")
        yield b
        b.close()


@pytest.fixture
def make(tmp_path, monkeypatch, browser):
    set_env(monkeypatch.setenv)
    made = []

    def _make(width=1440, **kw):
        w = World(tmp_path / f"w{len(made)}", **kw)
        srv = Served(w)
        page = browser.new_page(viewport={"width": width, "height": 900})
        page.on("dialog", lambda d: d.accept())
        page.goto(srv.url)
        page.wait_for_selector(".story[data-key='KAN-8']")
        made.append((srv, page))
        return w, page

    yield _make
    for srv, page in made:
        page.close()
        srv.stop()
    clear_secrets()


def open_story(page, key="KAN-8"):
    page.click(f".story[data-key='{key}']")
    page.wait_for_selector("h1")


def generate(page):
    open_story(page)
    page.click("#genBtn")
    page.wait_for_selector(".case", timeout=60000)


BAD_TEXT = re.compile(r"\bnull\b|\bundefined\b|\[object", re.I)


def assert_clean(page, selector="body"):
    """No leftover JS values shown as text: "null", "undefined" or "[object ...]"."""
    text = page.inner_text(selector)
    hit = BAD_TEXT.search(text)
    assert not hit, f"{selector} shows {hit.group(0)!r}: ...{text[max(0, hit.start() - 60):hit.end() + 60]}..."


def left_status(page, key="KAN-8"):
    return page.inner_text(f".story[data-key='{key}'] .st")


def test_layout(make):
    w, page = make()
    assert page.locator(".story").count() == 5
    page.fill("#search", "kan-4")
    assert page.locator(".story").count() == 1
    page.fill("#search", "sign in")
    assert page.locator(".story").count() >= 1
    page.fill("#search", "no such story")
    assert page.locator(".story").count() == 0
    page.fill("#search", "")
    open_story(page)
    assert page.inner_text(".pane .key").startswith("KAN-8")
    assert page.locator("details.ac[open]").count() == 1
    page.click("details.ac summary")
    assert page.locator("details.ac[open]").count() == 0
    assert "QMetry push: on" in page.inner_text("#pushPill")
    assert_clean(page)


def test_needs_input(make):
    issues = kan_issues()
    issues["KAN-6"]["fields"]["labels"] = ["aurora"]
    w, page = make(issues=issues)
    assert "Needs input" in left_status(page, "KAN-6")
    open_story(page, "KAN-6")
    assert "label" in page.inner_text("#stopPanel").lower()
    assert_clean(page)


def test_generate_shows_steps_then_draft(make):
    w, page = make(slow=0.25)
    open_story(page)
    page.click("#genBtn")
    page.wait_for_selector("#progress")
    seen = set()
    t = time.time()
    while page.locator(".case").count() == 0 and time.time() - t < 60:
        if page.locator("#progStep").count():
            seen.add(page.inner_text("#progStep"))
        time.sleep(0.1)
    assert page.locator(".case").count() > 0
    assert {"Planning", "Writing cases"} & seen, seen
    page.wait_for_function("document.querySelector(\".story[data-key='KAN-8'] .st\").textContent.startsWith('Draft')")
    assert_clean(page)
    page.locator(".case").first.locator(".head").click()
    assert_clean(page)                          # the open editor too


def test_edit_validate_save(make):
    w, page = make()
    generate(page)
    first = page.locator(".case").first
    first.locator(".head").click()
    page.fill("#f-sum", "Edited summary from the browser")
    assert first.locator(".sum").inner_text() == "Edited summary from the browser"
    assert page.is_visible("#saveBtn") and page.is_disabled("#previewBtn")
    page.fill("textarea[data-step='0'][data-k='expected_outcome']", "")
    page.click("#saveBtn")
    page.wait_for_selector("#problems")
    assert page.locator("textarea.bad").count() == 1
    page.fill("textarea[data-step='0'][data-k='expected_outcome']", "The page shows the result")
    v1 = page.evaluate("S.detail.testcases.version")
    page.click("#saveBtn")
    page.wait_for_function(f"S.detail && S.detail.testcases && S.detail.testcases.version !== '{v1}' && !S.dirty")
    d = w.app.state.cfg.out_dir / "AUR-205" / "history"
    assert list(d.glob("*.json"))
    assert page.locator(".case .sum").first.inner_text() == "Edited summary from the browser"


def test_add_case_and_commit_then_changed(make):
    w, page = make()
    generate(page)
    n = page.locator(".case").count()
    page.click("#addCase")
    page.fill("#f-sum", "A case written by a person")
    page.fill("textarea[data-step='0'][data-k='step_description']", "Open Supply Protection")
    page.fill("textarea[data-step='0'][data-k='expected_outcome']", "The page opens")
    page.click(".chip >> nth=0")
    page.click("#saveBtn")
    page.wait_for_function("!S.dirty && S.draft && S.draft.every(c => !c.id.startsWith('new-'))")
    assert page.locator(".case").count() == n + 1
    page.click("#previewBtn")
    page.wait_for_selector("#pvCounts")
    assert page.inner_text("#pvCounts").startswith(f"{n + 1} new, 0 update")
    assert_clean(page, "#mBox")
    # the preview table shows one real row per case (plus a hidden steps row), never "[object ...]" text
    assert_clean(page, "#mBox")
    rows = page.locator("table.pv tbody > tr")
    assert rows.count() == 2 * (n + 1)
    assert page.locator("table.pv tbody > tr:not([hidden])").count() == n + 1
    first = page.locator("table.pv tbody > tr").first
    assert first.locator("td").count() == 6 and first.locator("td").nth(0).inner_text() == "Create"
    first.click()
    assert page.locator("table.pv tbody > tr").nth(1).is_visible()      # clicking a row shows its steps
    page.click("#approveBtn")
    page.wait_for_function(f"document.querySelectorAll('.case .cs.ok').length === {n + 1}", timeout=30000)
    page.wait_for_function("document.querySelector(\".story[data-key='KAN-8'] .st\").textContent === 'Committed'")
    assert len(w.qm.cases) == n + 1
    page.locator(".case").first.locator(".head").click()
    page.fill("#f-sum", "Changed after commit")
    page.click("#saveBtn")
    # save clears the dirty flag before the story is reloaded, so wait for the reloaded label itself
    page.wait_for_function("document.querySelectorAll('.case .cs.chg').length === 1", timeout=15000)
    page.wait_for_function("document.querySelector('#previewBtn').textContent === 'Preview commit (1)'")


def test_dry_run_sends_nothing(make):
    w, page = make(push=False)
    generate(page)
    page.click("#previewBtn")
    page.wait_for_selector("#pushOffBanner")
    assert_clean(page, "#mBox")                 # push-off banner shown, empty sections show nothing
    page.click("#approveBtn")
    page.wait_for_function("document.querySelector('#toast').textContent.includes('Nothing was sent')")
    assert w.qm.writes() == []


def test_theme_and_screenshots(make):
    SHOTS.mkdir(parents=True, exist_ok=True)
    w, page = make()
    generate(page)
    page.locator(".case").first.locator(".head").click()
    for theme in ("light", "dark"):
        page.evaluate(f"setTheme('{theme}')")
        assert page.evaluate("document.documentElement.dataset.theme") == theme
        page.screenshot(path=str(SHOTS / f"ui-1440-{theme}.png"))
    page.click("#themeBtn")
    assert page.evaluate("document.documentElement.dataset.theme") == "light"
    w2, small = make(width=800)
    generate(small)
    for theme in ("light", "dark"):
        small.evaluate(f"setTheme('{theme}')")
        small.screenshot(path=str(SHOTS / f"ui-800-{theme}.png"))
    assert len(list(SHOTS.glob("ui-*.png"))) == 4


def test_types_summary_filter_and_gap(make):
    """Spec improvements/01: test types summary, click-to-filter, Show all, gap chip, light/dark, compact."""
    import json
    SHOTS.mkdir(parents=True, exist_ok=True)
    w, page = make(width=1280)
    generate(page)
    page.wait_for_selector("#types")
    ts = page.evaluate("S.detail.testcases.type_summary")
    assert ts["available"] and len(ts["types"]) == 13
    applied = [x for x in ts["types"] if x["applies"] is True]
    chips = page.locator(".tchips .tchip")
    assert chips.count() == len(applied)
    for i, x in enumerate(applied):
        assert chips.nth(i).inner_text().startswith(x["short"])
        if not x["gap"] and not (x["covered_by"] and not x["count"]):
            assert chips.nth(i).inner_text().endswith(str(x["count"]))
    assert f"{ts['applied']} apply" in page.inner_text("#types .th")
    order = page.eval_on_selector_all(".case", "ns => ns.map(n => n.dataset.id)")
    total = len(order)
    # filter by the first applied type that has cases
    i, x = next((i, x) for i, x in enumerate(applied) if x["count"])
    chips.nth(i).click()
    assert page.locator(".case").count() == x["count"]
    assert page.eval_on_selector_all(".case", "ns => ns.map(n => n.dataset.id)") == x["cases"]
    assert f"({x['count']} of {total}) · {x['type']}" in page.inner_text(".listhead h2")
    assert page.locator(".tchips .tchip.on").get_attribute("aria-pressed") == "true"
    # Show all restores every case in the same order
    page.click("#showAll")
    assert page.eval_on_selector_all(".case", "ns => ns.map(n => n.dataset.id)") == order
    assert page.locator("#showAll").count() == 0
    # clicking the same chip twice clears the filter; Esc clears it too
    chips.nth(i).click()
    chips.nth(i).click()
    assert page.locator(".case").count() == total
    chips.nth(i).click()
    page.locator(".tchips .tchip.on").press("Escape")
    assert page.locator(".case").count() == total
    # "Doesn't apply" lists each type with its reason
    na = [x for x in ts["types"] if x["applies"] is not True]
    page.click("#typesNa summary")
    items = page.locator("#typesNa li")
    assert items.count() == len(na)
    assert items.nth(0).inner_text().startswith(f"{na[0]['type']}: {na[0]['why']}")
    # compact: the chip row is at most 2 rows high at 1280 px
    row = page.locator(".tchips").bounding_box()["height"]
    one = chips.first.bounding_box()["height"]
    assert row <= 2 * one + 8, (row, one)
    for theme in ("light", "dark"):
        page.evaluate(f"setTheme('{theme}')")
        page.locator("#types").screenshot(path=str(SHOTS / f"types-1280-{theme}.png"))
    assert_clean(page)
    # gap: make a 0-case type apply in this test's own file, reload, and look for the gap chip
    p = w.cfg.out_dir / "AUR-205" / "AUR-205-testcases.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    zero = next(x["type"] for x in ts["types"] if x["count"] == 0)
    for e in data["ui_type_plan"]:
        if e["type"] == zero:
            e["applies"], e["why"] = True, "Test gap"
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    page.reload()
    page.wait_for_selector(".story[data-key='KAN-8']")
    open_story(page)
    page.wait_for_selector("#types")
    gap = page.locator(".tchip.gap")
    assert gap.count() == 1 and "gap" in gap.inner_text()
    assert "1 gap" in page.inner_text("#types .th")
    gap.click()
    assert page.locator(".case").count() == 0 and "No cases for this type yet." in page.inner_text("#cases")
    page.evaluate("setTheme('dark')")
    page.locator("#types").screenshot(path=str(SHOTS / "types-1280-gap-dark.png"))
    assert_clean(page)
