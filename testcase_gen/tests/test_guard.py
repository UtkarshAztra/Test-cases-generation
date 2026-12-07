"""Guard tests against the local fixture site (127.0.0.1 only)."""
import pytest

from testcase_gen.agent.config import load_config
from testcase_gen.runner.guard import Guard, SafetyAbort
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


def _cfg(**run):
    base = {"allowed_hosts": ["127.0.0.1"], "step_timeout_ms": 3000}
    base.update(run)
    return load_config().with_overrides({"run": base})


@pytest.fixture
def page_guard(site, browser):
    url, s = site
    s.reset()
    ctx = browser.new_context()
    g = Guard(_cfg(), ctx).install()
    page = ctx.new_page()
    page.goto(url + "/")
    page.get_by_role("cell", name="SKU-A").wait_for()
    yield page, g, s
    ctx.close()


def test_click_approve_raises_and_counter_stays_zero(page_guard):
    page, g, s = page_guard
    with pytest.raises(SafetyAbort):
        g.before_click(page.get_by_role("button", name="Approve", exact=True))
    with pytest.raises(SafetyAbort):     # icon button: name only in aria-label
        g.before_click(page.locator("#approve-icon"))
    with pytest.raises(SafetyAbort):     # located by css, name resolved from the element itself
        g.before_click(page.locator("#approve"))
    assert s.approve_count == 0
    assert any(e["event"] == "blocked_click" for e in g.log)


def test_other_clicks_allowed(page_guard):
    page, g, s = page_guard
    g.before_click(page.get_by_role("button", name="Sign in"))
    g.before_click(page.get_by_role("button", name="Flex window"))
    assert g.aborted is None


def test_direct_fetch_is_aborted_even_without_pattern(page_guard):
    page, g, s = page_guard                    # run.blocked_requests is empty here
    r = page.evaluate("() => fetch('/api/approve', {method: 'POST'}).then(() => 'sent', () => 'blocked')")
    assert r == "blocked"
    assert s.approve_count == 0
    with pytest.raises(SafetyAbort):
        g.raise_if_aborted()


def test_blocked_requests_pattern(site, browser):
    url, s = site
    s.reset()
    ctx = browser.new_context()
    g = Guard(_cfg(blocked_requests=["*/api/stats*"]), ctx).install()
    page = ctx.new_page()
    page.goto(url + "/")
    r = page.evaluate("() => fetch('/api/stats').then(() => 'sent', () => 'blocked')")
    assert r == "blocked" and g.aborted is not None
    ctx.close()


def test_ui_approve_click_without_guard_check_is_still_blocked_by_network(page_guard):
    page, g, s = page_guard
    page.locator("#approve").click()          # bypasses before_click: layer 3 must stop it
    page.wait_for_timeout(300)
    assert s.approve_count == 0
    assert g.aborted is not None


def test_wrong_signins_limit():
    g = Guard(_cfg())
    for _ in range(4):
        g.record_signin(False)
    with pytest.raises(SafetyAbort):
        g.record_signin(False)
    assert g.wrong_in_a_row == 4


def test_correct_signin_resets():
    g = Guard(_cfg())
    for _ in range(4):
        g.record_signin(False)
    g.record_signin(True)
    assert g.wrong_in_a_row == 0
    g.record_signin(False)
    g.reset_after_correct()
    assert g.wrong_in_a_row == 0


def test_check_host():
    g = Guard(_cfg())
    g.check_host("http://127.0.0.1:8123/login")
    with pytest.raises(SafetyAbort):
        g.check_host("https://example.org")
    with pytest.raises(SafetyAbort):
        Guard(_cfg(allowed_hosts=[])).check_host("http://127.0.0.1/")


def test_navigation_to_other_host_aborted(page_guard):
    page, g, s = page_guard
    with pytest.raises(Exception):
        page.goto("http://localhost.invalid/", timeout=3000)
    assert g.aborted is not None


def test_limit_comes_from_config():
    g = Guard(_cfg(max_wrong_signins=1))
    g.record_signin(False)
    with pytest.raises(SafetyAbort):
        g.record_signin(False)
