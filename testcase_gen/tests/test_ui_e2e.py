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
    """Spec Phase1/improvements/Phase1/01.test-types-summary: test types summary, click-to-filter, Show all, gap chip, light/dark, compact."""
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


# ---------------------------------------------------------------- review details (spec Phase1/improvements/review-details/02)
def _copy_real(w, s="AUR-201", trace=False):
    """Copy a real generated story (read-only source) into this test's tmp out folder."""
    import shutil
    src = REPO / "out" / s
    if not (src / f"{s}-testcases.json").exists():
        pytest.skip(f"out/{s} not present")
    dst = w.cfg.out_dir / s
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src / f"{s}-testcases.json", dst / f"{s}-testcases.json")
    if (src / "steps").is_dir():
        shutil.copytree(src / "steps", dst / "steps")
    if trace and (src / "trace").is_dir():
        shutil.copytree(src / "trace", dst / "trace")
    return dst


def _ids(page):
    return page.eval_on_selector_all(".case", "ns => ns.map(n => n.dataset.id)")


def test_review_summary_kan4(make):
    import json
    SHOTS.mkdir(parents=True, exist_ok=True)
    w, page = make(width=1280)
    dst = _copy_real(w)
    d = json.loads((dst / "AUR-201-testcases.json").read_text(encoding="utf-8"))
    if d.get("generated") != "2026-12-09" or len(d["test_cases"]) != 26:
        pytest.skip("AUR-201 was regenerated; spec §1.2 numbers no longer apply")
    open_story(page, "KAN-4")
    page.wait_for_selector("#review")
    line = page.locator("#review > summary")
    assert line.inner_text().strip() == \
        "Playbook adherence 18 of 26 · 8 with issues · Coverage 5 of 5 ACs · Review 2 rounds · 14 open"
    # compact: one line when closed
    assert line.bounding_box()["height"] <= page.locator("#types .th").bounding_box()["height"] + 18
    order = _ids(page)
    line.click()
    chips = page.locator("#rv-rules .rchip")
    assert sorted(int(t.rsplit(" ", 1)[1]) for t in chips.all_inner_texts()) == [1, 1, 2, 2, 2, 2]
    for theme in ("light", "dark"):
        page.evaluate(f"setTheme('{theme}')")
        page.locator("#review").screenshot(path=str(SHOTS / f"review-1280-{theme}.png"))
    page.evaluate("setTheme('light')")
    page.locator("#rv-rules .rchip", has_text="Steps clear").click()
    assert "(2 of 26) · Rule: Steps clear" in page.inner_text(".listhead h2")
    assert _ids(page) == ["AUR-201-TC01", "AUR-201-TC26"]
    page.click("#showAll")
    assert _ids(page) == order
    # coverage
    page.click("#rv-coverage > summary")
    acs = page.locator("#rv-coverage .rchip").all_inner_texts()
    assert acs == ["AC1 · 3 cases", "AC2 · 1 case", "AC3 · 11 cases", "AC4 · 10 cases", "AC5 · 1 case"]
    assert page.locator("#rv-coverage .rnote").count() == 2
    assert "(1 reviewer note)" in page.inner_text("#toTypes")
    page.locator("#rv-coverage .rchip", has_text="AC2").click()
    assert _ids(page) == ["AUR-201-TC23"] and "· AC2" in page.inner_text(".listhead h2")
    page.locator("#rv-coverage .rchip.on").press("Escape")
    assert len(_ids(page)) == 26
    # rounds and still open
    page.click("#rv-rounds > summary")
    r1 = page.locator("#rv-rounds details[data-round='1']")
    assert "11 findings · fix changed 9 cases" in r1.locator("summary").inner_text()
    assert "14 findings · not fixed (last round)" in page.inner_text("#rv-rounds details[data-round='2'] summary")
    assert "Round 1 → 2: 8 no longer reported · 3 still · 11 new" in page.inner_text("#rv-rounds")
    r1.locator("summary").click()
    assert r1.locator(".na .clink").count() == 9
    page.click("#rv-open > summary")
    assert "Still open (14)" in page.inner_text("#rv-open > summary")
    # per case: header badge and the playbook adherence block
    assert page.locator(".case[data-id='AUR-201-TC26'] .ibadge").inner_text() == "2 issues"
    assert page.locator(".case[data-id='AUR-201-TC03'] .ibadge").count() == 0
    page.locator("#rv-open .clink", has_text="TC26").first.click()
    adh = page.locator("#adh")
    assert [x for x in adh.locator("> ul .ar").evaluate_all("ns => ns.map(n => n.dataset.rule)")] == ["Q3", "A1"]
    assert "Fix:" in adh.inner_text()
    adh.locator("#allRules summary").click()
    assert adh.locator("#allRules li.ar").count() == 13
    assert adh.locator("#allRules li.ar", has_text="No issue found").count() == 11
    assert_clean(page)
    assert "accuracy" not in page.inner_text("body").lower()


def test_review_gap_and_edit(make):
    import json
    w, page = make(width=1280)
    generate(page)
    page.wait_for_selector("#review")
    p = w.cfg.out_dir / "AUR-205" / "AUR-205-testcases.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    first = data["test_cases"][0]["id"]
    data["acceptance_criteria"]["AC99"] = "A criterion no case covers"
    data["review_rounds"] = [{"round": 1, "rule_issues": [], "flags": [],
                              "quality_issues": [{"case": first, "rule": "Exact test data is given wherever input is needed.",
                                                  "detail": "Input is vague.", "fix": "Give the value."}]}]
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    page.reload()
    page.wait_for_selector(".story[data-key='KAN-8']")
    open_story(page)
    page.click("#review > summary")
    page.click("#rv-coverage > summary")
    gap = page.locator("#rv-coverage .rchip.gap")
    assert gap.count() == 1 and gap.inner_text() == "AC99 · gap"
    gap.click()
    assert page.locator(".case").count() == 0 and "No case covers AC99 yet." in page.inner_text("#cases")
    assert page.locator("#addCase").is_visible()
    page.click("#showAll")
    # reviewer finding shows as failed, then turns stale after an edit + save
    page.click(f".case[data-id='{first}'] .head")
    assert page.locator("#adh > ul li.ar.fail[data-rule='Q4']").count() == 1
    page.locator("[aria-label='Step 1 action']").fill("Click Save and wait.")
    assert page.locator("#reviewDirty").is_visible()
    page.click("#saveBtn")
    page.wait_for_selector(f".case[data-id='{first}'] .ebadge")
    page.click(f".case[data-id='{first}'] .head")
    assert page.locator("#adh > ul li.ar.rstale[data-rule='Q4']").count() == 1
    assert "1 edited since review" in page.inner_text("#review")
    assert_clean(page)


def test_filters_exclusive(make):
    w, page = make(width=1280)
    _copy = _copy_real(w)  # noqa: F841 - real data has both type and rule chips
    open_story(page, "KAN-4")
    page.wait_for_selector("#review")
    page.locator(".tchips .tchip").first.click()
    assert page.locator(".tchips .tchip.on").count() == 1
    page.click("#review > summary")
    page.locator("#rv-rules .rchip").first.click()
    assert "· Rule:" in page.inner_text(".listhead h2")
    assert page.locator(".tchips .tchip.on").count() == 0
    assert page.locator("#rv-rules .rchip.on").count() == 1
    page.locator("#rv-rules .rchip.on").press("Escape")
    assert page.locator("#showAll").count() == 0


# ---------------------------------------------------------------- dashboard (spec Phase1/improvements/dashboard/03)
def _real_world(make):
    import json
    import shutil
    w, page = make(width=1280)
    for s in ("AUR-201", "AUR-202", "AUR-203"):
        dst = _copy_real(w, s, trace=True)
        if json.loads((dst / f"{s}-testcases.json").read_text(encoding="utf-8")).get("generated") != "2026-12-09":
            pytest.skip(f"{s} was regenerated; spec §1.2 numbers no longer apply")
    if not (REPO / "out" / "qmetry-map.json").exists():
        pytest.skip("out/qmetry-map.json not present")
    shutil.copyfile(REPO / "out" / "qmetry-map.json", w.cfg.out_dir / "qmetry-map.json")
    page.set_viewport_size({"width": 1280, "height": 800})
    return w, page


def _open_dash(page):
    page.click("#dashBtn")
    page.wait_for_selector("#dTiles")


def test_dashboard_real_numbers(make):
    from testcase_gen.agent.knowledge import Knowledge
    w, page = _real_world(make)
    _open_dash(page)
    assert page.get_attribute("#dashBtn", "aria-pressed") == "true"
    assert page.is_visible(".story[data-key='KAN-4']")  # the story list stays
    tiles = page.inner_text("#dTiles")
    for text in ("64", "40 in QMetry", "20", "of 20 ACs", "0 gaps", "45", "of 64", "19 with issues",
                 "27 open review flags", "3 generated", "2 committed to QMetry", "2 not started"):
        assert text in tiles, text
    assert page.inner_text("#dPriority") == "Critical 5 · High 26 · Medium 30 · Low 3"
    qs = sum(1 for q in Knowledge(w.cfg.knowledge_dir).questions() if q.get("status") == "open"
             and q.get("story") in {f"AUR-{200 + n}" for n in range(1, 6)} | {f"KAN-{n}" for n in range(4, 9)})
    assert f"{qs} open questions" in tiles
    rows = page.locator("#dTypes .trow")
    assert rows.count() == 13
    assert [r.split("\n")[-1] for r in rows.all_inner_texts()] == \
        ["3", "29", "5", "5", "4", "12", "8", "41", "1", "5", "0", "0", "0"]
    runs = page.inner_text("#dRuns")
    for text in ("14 m 27 s", "6 m 18 s", "9 m 44 s", "21 (6)", "12 (1)", "15 (3)", "26 → 26 → 26"):
        assert text in runs, text
    st = page.locator("#dStories tbody tr")
    assert st.count() == 5
    kan4 = page.inner_text("#dStories tr[data-key='KAN-4']")
    for text in ("26", "9/13", "5 of 5", "18 of 26", "8 with issues", "26 of 26", "Committed"):
        assert text in kan4, text
    # first screen: tiles and both charts end above the fold
    for sel in ("#dTiles", "#dTypes", "#dRuns"):
        box = page.locator(sel).bounding_box()
        assert box["y"] + box["height"] <= 800, sel
    assert "accuracy" not in page.inner_text("#pane").lower()
    assert_clean(page, "#pane")


def test_dashboard_row_opens_story(make):
    w, page = _real_world(make)
    _open_dash(page)
    page.click("#dStories tr[data-key='KAN-4']")
    page.wait_for_selector("#review")
    assert page.inner_text("h1") != "Dashboard"
    assert page.get_attribute("#dashBtn", "aria-pressed") == "false"
    assert page.get_attribute(".story[data-key='KAN-4']", "aria-current") == "true"
    # back to the dashboard and Enter on the story already open
    _open_dash(page)
    page.focus("#dStories tr[data-key='KAN-4']")
    page.keyboard.press("Enter")
    page.wait_for_selector("#review")
    assert page.evaluate("S.view") == "story" and page.evaluate("S.cur") == "KAN-4"
    # the left list also leaves the dashboard
    _open_dash(page)
    page.click(".story[data-key='KAN-5']")
    page.wait_for_selector("#review")
    assert page.evaluate("S.cur") == "KAN-5"


def test_dashboard_dirty_confirm(make):
    w, page = make()
    generate(page)
    page.locator(".case").first.locator(".head").click()
    page.fill("#f-sum", "Unsaved edit")
    page.evaluate("window.confirm = () => false")
    page.click("#dashBtn")
    assert page.evaluate("S.view") == "story" and page.evaluate("S.dirty") is True
    assert page.locator(".case .sum").first.inner_text() == "Unsaved edit"
    page.evaluate("window.confirm = () => true")
    page.click("#dashBtn")
    page.wait_for_selector("#dTiles")
    assert page.evaluate("S.dirty") is False


def test_dashboard_screenshots(make):
    SHOTS.mkdir(parents=True, exist_ok=True)
    w, page = _real_world(make)
    _open_dash(page)
    for theme in ("light", "dark"):
        page.evaluate(f"setTheme('{theme}')")
        page.screenshot(path=str(SHOTS / f"dashboard-1280-{theme}.png"), full_page=True)
        page.locator("#dStories").screenshot(path=str(SHOTS / f"dashboard-stories-1280-{theme}.png"))
        assert_clean(page, "#pane")


# ---------------------------------------------------------------- open questions chat (spec Phase1/improvements/open-questions-chat/04)
def test_questions_chat_kan5(make):
    import json
    SHOTS.mkdir(parents=True, exist_ok=True)
    w, page = make(width=1280)
    open_story(page, "KAN-5")
    page.wait_for_selector("#qBtn:not([hidden])")
    counts = page.evaluate("S.q.data.counts")
    assert page.inner_text("#qBadge") == f"{counts['story']} · {counts['total']}"
    if counts != {"story": 11, "total": 54}:
        print("knowledge changed since 2026-12-10:", counts)
    else:
        assert page.inner_text("#qBadge") == "11 · 54"
    assert page.locator("#qLine").is_visible() and f"Open questions: {counts['story']}" in page.inner_text("#qLine")
    assert "Open questions (" not in page.inner_text("#pane")
    # give KAN-5 saved cases (fake LLM) so the finish screen can offer a re-generate
    page.click("#genBtn")
    page.wait_for_selector(".case", timeout=60000)
    page.wait_for_function("S.q.data && S.q.data.counts.story > 0")
    page.click("#qLine")
    page.wait_for_selector("#qCard")
    body = page.inner_text("#qStatus")
    total = page.evaluate("S.q.data.counts.total")
    assert f"You have {total} open question" in body and "Let's start with KAN-5" in body
    team0 = page.evaluate("S.q.queue.filter(x => x.st === 'team').length")
    # no repeated texts in KAN-5's queue
    texts = page.evaluate("S.q.queue.filter(x => x.key === 'KAN-5').map(x => x.entry.text.toLowerCase().replace(/\\s+/g, ' ').trim())")
    assert len(texts) == len(set(texts)) > 0
    assert page.inner_text("#qNum") == f"Question 1 of {total}"
    assert "KAN-5 · story question 1 of" in page.inner_text("#qCard") and "Why: " in page.inner_text("#qCard")
    # 1) answer
    first = page.evaluate("S.q.queue[S.q.pos].entry")
    before = page.evaluate("S.q.data.counts")
    page.fill("#qAns", "Yes, this is intended.")
    page.click("#qSave")
    page.wait_for_function("S.q.answered.length === 1")
    # the chat redraws after its follow-up GET /api/questions: wait for the drawn text, not the JS state
    page.wait_for_function("document.querySelector('#qStatus').innerText.includes('Saved as D-')")
    page.wait_for_function(f"S.q.data.counts.total === {before['total'] - 1}")
    decs = json.loads((w.cfg.knowledge_dir / "decisions" / "decisions.json").read_text(encoding="utf-8"))
    qs = {q["id"]: q for q in json.loads((w.cfg.knowledge_dir / "decisions" / "questions.json").read_text(encoding="utf-8"))}
    assert qs[decs[-1]["question"]]["status"] == "answered" and "Answer: Yes, this is intended." in decs[-1]["decided"]
    if first["stored"]:
        assert decs[-1]["question"] == first["ids"][0]
    # 2) skip, 3) ask the team, then back shows the marked card
    page.click("#qSkip")
    page.wait_for_selector("#qCard")
    marked_text = page.evaluate("S.q.queue[S.q.pos].entry.text")
    page.click("#qTeam")
    page.wait_for_function(f"S.q.queue.filter(x => x.st === 'team').length === {team0 + 1}")
    page.click("#qPrev")
    assert page.inner_text("#qTeam") == "Unmark" and page.locator("#qMarked").is_visible()
    for theme in ("light", "dark"):
        page.evaluate(f"setTheme('{theme}')")
        page.locator("#qChat").screenshot(path=str(SHOTS / f"qchat-1280-{theme}.png"))
    page.evaluate("setTheme('light')")
    # finish: affected story, re-generate, copy
    page.click("#qFinish")
    page.wait_for_selector("#qFinishView")
    fin = page.inner_text("#qFinishView")
    assert f"Answered 1 · skipped 1 · ask the team {team0 + 1}" in fin and "KAN-5" in fin
    page.wait_for_function("!document.querySelector('#qCopy').disabled")
    page.evaluate("() => { navigator.clipboard.writeText = () => Promise.reject(new Error('denied')); }")
    page.click("#qCopy")
    team = page.input_value("#qTeamText")
    assert team.startswith("Questions for the team") and "KAN-5" in team and marked_text[:40] in team
    assert not page.locator("#qRegen").is_disabled()
    page.click("#qRegen")  # the fixture accepts the confirm dialog
    page.wait_for_selector("#qFinishView .qaff[data-story='KAN-5'] .qm")
    assert "re-generate:" in page.inner_text("#qFinishView .qaff[data-story='KAN-5']")
    assert w.qm.writes() == []
    page.click("#qClose")
    assert page.locator("#qChat").is_hidden()
    page.screenshot(path=str(SHOTS / "qchat-button-1280.png"))
    btn, bar = page.locator("#qBtn").bounding_box(), page.locator("#previewBtn").bounding_box()
    if bar:
        assert btn["x"] > bar["x"] + bar["width"] or btn["y"] + btn["height"] < bar["y"], (btn, bar)
    assert_clean(page)


# ---------------------------------------------------------------- chat navigation, filters, big view (open-questions-chat follow-up)
def _chat(w, page, key="KAN-4"):
    """Open the chat on a story. Marks copied from the real knowledge are cleared in the test copy first,
    so the tests start from a known state."""
    import json
    qp = w.cfg.knowledge_dir / "decisions" / "questions.json"
    qs = json.loads(qp.read_text(encoding="utf-8"))
    for q in qs:
        q.pop("ask_team", None)
    qp.write_text(json.dumps(qs, indent=2, ensure_ascii=False), encoding="utf-8")
    open_story(page, key)
    page.wait_for_selector("#qLine:not([hidden])")
    page.click("#qLine")
    page.wait_for_selector("#qCard")
    return page.evaluate("S.q.queue.length")


def _num(page):
    return page.inner_text("#qNum")


def test_qchat_back_forward_jump(make):
    w, page = make(width=1280)
    n = _chat(w, page)
    assert n > 16 and _num(page) == f"Question 1 of {n}"
    assert page.locator("#qPrev").is_disabled()
    sts = page.evaluate("S.q.queue.map(x => x.st)")
    page.click("#qFwd")
    assert _num(page) == f"Question 2 of {n}"
    page.click("#qFwd")
    assert _num(page) == f"Question 3 of {n}"
    page.click("#qPrev")
    assert _num(page) == f"Question 2 of {n}"
    assert page.evaluate("S.q.queue.map(x => x.st)") == sts  # Forward/Back mark nothing
    # jump straight to a number
    page.fill("#qJump", "16")
    page.click("#qJumpGo")
    assert _num(page) == f"Question 16 of {n}" and page.get_attribute("#qCard", "data-num") == "16"
    page.fill("#qJump", str(n + 5))
    page.press("#qJump", "Enter")
    assert f"from 1 to {n}" in page.inner_text("#qChat") and _num(page) == f"Question 16 of {n}"
    page.fill("#qJump", str(n))
    page.click("#qJumpGo")
    assert _num(page) == f"Question {n} of {n}" and page.locator("#qFwd").is_disabled()
    assert w.qm.writes() == []
    assert_clean(page)


def test_qchat_filters_and_single_status(make):
    w, page = make(width=1280)
    n = _chat(w, page)
    team0 = page.evaluate("S.q.queue.filter(x => x.st === 'team').length")
    assert page.get_attribute("#qf-all", "aria-pressed") == "true"
    page.click("#qSkip")
    page.click("#qSkip")
    assert _num(page) == f"Question 3 of {n}"
    # only the latest short status, never a stack
    assert page.locator("#qChat .qmsg.bot").count() == 1 and "Skipped question 2" in page.inner_text("#qStatus")
    page.click("#qTeam")
    page.wait_for_function(f"S.q.queue.filter(x => x.st === 'team').length === {team0 + 1}")
    counts = {f: page.inner_text(f"#qf-{f} b") for f in ("all", "open", "skipped", "team")}
    assert counts == {"all": str(n), "open": str(n), "skipped": "2", "team": str(team0 + 1)}
    # Skipped: only the two skipped, with their mark, answerable
    page.click("#qf-skipped")
    assert page.get_attribute("#qf-skipped", "aria-pressed") == "true"
    assert _num(page) == f"Question 1 of {n}" and "Skipped" in page.inner_text("#qCard .qtag")
    assert page.locator("#qAns").is_visible() and page.locator("#qPrev").is_disabled()
    page.click("#qFwd")
    assert _num(page) == f"Question 2 of {n}" and page.locator("#qFwd").is_disabled()
    # Ask the team: the one just marked is in it, with Unmark
    page.click("#qf-team")
    nums = page.evaluate("S.q.queue.filter(x => x.st === 'team').map(x => x.num)")
    assert 3 in nums
    page.fill("#qJump", "3")
    page.click("#qJumpGo")
    assert page.inner_text("#qTeam") == "Unmark" and page.locator("#qMarked").is_visible()
    assert page.get_attribute("#qf-team", "aria-pressed") == "true"
    # jumping to a number outside the filter switches to All
    page.fill("#qJump", "5")
    page.click("#qJumpGo")
    assert _num(page) == f"Question 5 of {n}" and page.get_attribute("#qf-all", "aria-pressed") == "true"
    # answer a skipped question later: Unanswered drops by one
    page.click("#qf-skipped")
    page.fill("#qAns", "Answered after skipping.")
    page.click("#qSave")
    page.wait_for_function("S.q.answered.length === 1")
    page.wait_for_function(f"document.querySelector('#qf-open b').textContent === '{n - 1}'")   # drawn after the reload
    assert page.inner_text("#qf-open b") == str(n - 1) and page.inner_text("#qf-skipped b") == "1"
    assert w.qm.writes() == []


def test_qchat_back_to_questions_and_reopen(make):
    w, page = make(width=1280)
    n = _chat(w, page)
    page.evaluate("window.__noReload = 1")
    page.click("#qSkip")
    page.click("#qTeam")
    # the ask-team call redraws the card when it returns: let it finish before clicking Finish
    page.wait_for_function("S.q.queue.some(x => x.st === 'team') && !S.q.busy")
    page.wait_for_selector("#qFinish")
    page.click("#qFinish")
    page.wait_for_selector("#qFinishView")
    assert not page.locator("#qFinSkipped").is_disabled()
    page.click("#qFinSkipped")
    page.wait_for_selector("#qCard")
    assert page.get_attribute("#qf-skipped", "aria-pressed") == "true" and _num(page) == f"Question 1 of {n}"
    page.click("#qFinish")
    page.click("#qFinTeam")
    assert page.get_attribute("#qf-team", "aria-pressed") == "true" and "Ask the team" in page.inner_text("#qCard .qtag")
    page.click("#qFinish")
    page.click("#qBackQs")
    page.wait_for_selector("#qCard")
    # close on the summary, reopen: back on the questions, never the old summary
    page.click("#qf-all")
    page.fill("#qJump", "7")
    page.click("#qJumpGo")
    page.click("#qFinish")
    page.click("#qClose")
    assert page.locator("#qChat").is_hidden()
    page.click("#qBtn")
    page.wait_for_selector("#qCard")
    assert page.locator("#qFinishView").count() == 0 and _num(page) == f"Question 7 of {n}"
    # close with the x and reopen from the story line: still where I left off
    page.click("#qX")
    page.click("#qLine")
    page.wait_for_selector("#qCard")
    assert _num(page) == f"Question 7 of {n}"
    assert page.evaluate("window.__noReload") == 1
    assert w.qm.writes() == []


def test_qchat_expand_shrink(make):
    SHOTS.mkdir(parents=True, exist_ok=True)
    w, page = make(width=1280)
    n = _chat(w, page)
    small = page.locator("#qChat").bounding_box()
    page.click("#qExpand")
    assert "big" in page.get_attribute("#qChat", "class")
    big = page.locator("#qChat").bounding_box()
    assert big["width"] > 1000 and big["width"] > small["width"]
    assert page.locator("#qList .qli").count() == n and page.locator("#qHist").is_visible()
    page.click("#qList .qli[data-num='3']")
    assert _num(page) == f"Question 3 of {n}"
    assert page.get_attribute("#qList .qli[data-num='3']", "aria-current") == "true"
    page.click("#qSkip")
    assert "Skipped" in page.inner_text("#qList .qli[data-num='3']")
    assert "Skipped Q3" in page.inner_text("#qHist")
    for b in ("#qSave", "#qSkip", "#qTeam", "#qPrev", "#qFwd", "#qJumpGo", "#qFinish", "#qShrink"):
        assert page.locator(b).is_visible(), b
    for theme in ("light", "dark"):
        page.evaluate(f"setTheme('{theme}')")
        page.screenshot(path=str(SHOTS / f"qchat-big-1280-{theme}.png"))
    page.evaluate("setTheme('light')")
    page.click("#qShrink")
    assert "big" not in page.get_attribute("#qChat", "class") and page.locator("#qList").count() == 0
    assert _num(page) == f"Question 4 of {n}"
    page.screenshot(path=str(SHOTS / "qchat-small-1280.png"))
    # Esc in the big view shrinks first, then closes
    page.click("#qExpand")
    page.focus("#qAns")
    page.keyboard.press("Escape")
    assert "big" not in page.get_attribute("#qChat", "class") and page.locator("#qChat").is_visible()
    page.focus("#qAns")
    page.keyboard.press("Escape")
    assert page.locator("#qChat").is_hidden()
    assert_clean(page)
