"""UI story list on top of jira_source (mocked Jira, no network)."""
import pytest

from testcase_gen.agent import config as C
from testcase_gen.agent import jira_source as js
from testcase_gen.agent import read_story as rs
from testcase_gen.agent.trace import clear_secrets
from testcase_gen.tests.test_jira_source import JIRA_FILE, TOKEN, FakeSession, jira_v3_issue
from testcase_gen.ui import stories as S
from testcase_gen.ui.errors import ApiError


@pytest.fixture
def kan():
    file_issues = {i["key"]: i for i in rs.load_jira(JIRA_FILE)["issues"]}
    return {f"KAN-{n}": jira_v3_issue(file_issues[f"AUR-{200 + n - 3}"], f"KAN-{n}") for n in range(4, 9)}


@pytest.fixture
def cfg(tmp_path):
    yield C.load_config().with_paths(out=tmp_path / "out")
    clear_secrets()


def client(issues, **kw):
    return js.JiraClient("https://jira.example.test", "someone@example.test", TOKEN, session=FakeSession(issues, **kw))


def test_key_maps(cfg):
    assert S.internal_key(cfg, "KAN-8") == "AUR-205"
    assert S.jira_key(cfg, "AUR-201") == "KAN-4"
    assert S.internal_key(cfg, "KAN-99") == "KAN-99"


def test_list_in_order_with_internal_keys(cfg, kan):
    d = S.list_stories(cfg, client(kan))
    assert [r["key"] for r in d["stories"]] == ["KAN-4", "KAN-5", "KAN-6", "KAN-7", "KAN-8"]
    assert [r["internal_key"] for r in d["stories"]] == [f"AUR-20{i}" for i in range(1, 6)]
    for r in d["stories"]:
        assert r["input_stop"] is None and r["story"]["acceptance_criteria"]
        assert r["story"]["page_labels"][0] in ("login", "supply-protection")
    assert S.cache_path(cfg).exists()


def test_bad_story_does_not_hide_others(cfg, kan):
    kan["KAN-6"]["fields"]["labels"] = ["aurora"]   # no page label left after drop_labels
    d = S.list_stories(cfg, client(kan))
    bad = [r for r in d["stories"] if r["input_stop"]]
    assert [r["key"] for r in bad] == ["KAN-6"] and "label" in bad[0]["input_stop"]["question"].lower()
    assert sum(1 for r in d["stories"] if r["story"]) == 4


def test_auth_error_maps_without_secret(cfg, kan):
    with pytest.raises(ApiError) as e:
        S.list_stories(cfg, client(kan, status=401))
    assert e.value.code == "JIRA_AUTH" and e.value.http == 502
    assert TOKEN not in str(e.value.body())


def test_cache_used_when_jira_fails(cfg, kan):
    S.list_stories(cfg, client(kan))
    d = S.stories(cfg, client(kan, status=500), refresh=True)
    assert d["from_cache"] is True and d["refresh_error"]["code"] == "JIRA_UNAVAILABLE"
    assert S.find(cfg, "AUR-205")["key"] == "KAN-8"
    with pytest.raises(ApiError) as e:
        S.find(cfg, "KAN-99")
    assert e.value.http == 404


def test_no_http_code_in_wrapper():
    src = (S.__file__)
    text = open(src, encoding="utf-8").read()
    assert "requests." not in text and "Session(" not in text
