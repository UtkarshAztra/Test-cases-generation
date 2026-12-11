"""Jira input source: mocked Jira Cloud responses (no network)."""
import copy
import json
import re

import pytest

from testcase_gen.agent import config as C
from testcase_gen.agent import jira_source as js
from testcase_gen.agent import pipeline
from testcase_gen.agent import read_story as rs
from testcase_gen.agent.trace import clear_secrets, redact
from testcase_gen.tests.conftest import PKG

JIRA_FILE = PKG / "knowledge" / "jira" / "aurora-jira-stories-real.json"
KNOW = PKG / "knowledge"
TOKEN = "tok-SECRET-123456"
NAMES = {"summary": "Summary", "description": "Description", "labels": "Labels"}


# ------------------------------------------------------------------ helpers
def _para(text):
    content = []
    for i, ln in enumerate(text.split("\n")):
        if i:
            content.append({"type": "hardBreak"})
        if ln:
            content.append({"type": "text", "text": ln})
    return {"type": "paragraph", "content": content}


def _heading(text):
    return {"type": "heading", "attrs": {"level": 3}, "content": [{"type": "text", "text": text}]}


def _olist(items):
    return {"type": "orderedList", "attrs": {"order": 1},
            "content": [{"type": "listItem", "content": [_para(t)]} for t in items]}


def _items(text):
    return [re.sub(r"^\d+\.\s+", "", ln.strip()) for ln in (text or "").splitlines() if ln.strip()]


def jira_v3_issue(file_issue, key, labels=None):
    """The shape KAN-4..8 were created in: description + 'Acceptance Criteria' + 'Open Questions' sections."""
    f = file_issue["fields"]
    doc = [_para(p) for p in f["description"].split("\n\n") if p.strip()]
    doc += [_heading("Acceptance Criteria"), _olist(_items(f["customfield_10100"]))]
    if f.get("customfield_10102"):
        doc += [_heading("Open Questions"), _olist(_items(f["customfield_10102"]))]
    return {"key": key, "fields": {
        "summary": f["summary"],
        "description": {"type": "doc", "version": 1, "content": doc},
        "labels": labels if labels is not None else ["aurora"] + f["labels"],
        "components": f.get("components") or [],
        "priority": f.get("priority"),
        "parent": f.get("parent"),
        "project": {"key": "KAN", "name": "My Design Team"},
        "issuetype": {"name": "Task"},
    }}


class Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


class FakeSession:
    """Answers GET /issue/<key> and /search/jql from a dict of issues; records every call."""

    def __init__(self, issues, *, status=200, page_size=None, names=None):
        self.issues, self.status, self.page_size = issues, status, page_size
        self.names = names or NAMES
        self.calls, self.headers, self.auth = [], {}, None

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, dict(params or {})))
        if self.status != 200:
            return Resp(self.status, {"errorMessages": ["nope"]})
        if "/search/jql" in url:
            keys = list(self.issues)
            start = int(params.get("nextPageToken") or 0)
            size = self.page_size or len(keys)
            page = keys[start:start + size]
            body = {"issues": [self.issues[k] for k in page], "names": self.names}
            if start + size < len(keys):
                body.update(nextPageToken=str(start + size), isLast=False)
            else:
                body["isLast"] = True
            return Resp(200, body)
        key = url.rsplit("/", 1)[-1]
        if key not in self.issues:
            return Resp(404, {"errorMessages": ["Issue does not exist"]})
        return Resp(200, {**self.issues[key], "names": self.names})


@pytest.fixture
def file_issues():
    return {i["key"]: i for i in rs.load_jira(JIRA_FILE)["issues"]}


@pytest.fixture
def kan(file_issues):
    """AUR-201..205 as they live in KAN (KAN-4..8)."""
    return {f"KAN-{n}": jira_v3_issue(file_issues[f"AUR-{200 + n - 3}"], f"KAN-{n}") for n in range(4, 9)}


@pytest.fixture
def cfg():
    return C.load_config().with_overrides({"input": {"source": "jira"}})


@pytest.fixture
def client_for():
    def make(issues, **kw):
        return js.JiraClient("https://example.atlassian.net", "someone@example.com", TOKEN,
                             session=FakeSession(issues, **kw))
    return make


# ------------------------------------------------------------------ ADF -> text
def test_adf_to_text_paragraphs_lists_and_inline():
    doc = {"type": "doc", "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": "line one", "marks": [{"type": "strong"}]},
                                          {"type": "hardBreak"}, {"type": "text", "text": "line two"}]},
        {"type": "orderedList", "attrs": {"order": 3}, "content": [
            {"type": "listItem", "content": [_para("third [RI-SP-1] *not markup*")]},
            {"type": "listItem", "content": [_para("fourth")]}]},
        {"type": "bulletList", "content": [{"type": "listItem", "content": [_para("dot")]}]},
        {"type": "paragraph", "content": [{"type": "mention", "attrs": {"text": "@Ann"}},
                                          {"type": "inlineCard", "attrs": {"url": "https://x.test/a"}}]},
    ]}
    assert js.adf_to_text(doc) == ("line one\nline two\n\n3. third [RI-SP-1] *not markup*\n4. fourth\n\n- dot"
                                   "\n\n@Annhttps://x.test/a")
    assert js.adf_to_text("plain") == "plain" and js.adf_to_text(None) == ""


def test_split_sections_by_heading_name():
    doc = {"type": "doc", "content": [_para("As a user, I want x, so that y."), _para("Page: Home"),
                                      _heading("acceptance criteria:"), _olist(["a", "b"]),
                                      _heading("Notes for devs"), _para("kept in AC section text"),
                                      _heading("OPEN QUESTIONS"), _olist(["q?"])]}
    head, sec = js.split_sections(doc)
    assert head == "As a user, I want x, so that y.\n\nPage: Home"
    assert sec["Acceptance Criteria"].startswith("1. a\n2. b")
    assert "Notes for devs" in sec["Acceptance Criteria"]
    assert sec["Open Questions"] == "1. q?"


# ------------------------------------------------------------------ mapping parity
@pytest.mark.parametrize("n", range(4, 9))
def test_jira_story_matches_file_story(n, kan, cfg, client_for):
    src = f"AUR-{200 + n - 3}"
    from_file = rs.read_one(JIRA_FILE, src, knowledge_root=KNOW)
    from_jira = js.read_one(cfg, f"KAN-{n}", knowledge_root=KNOW, client=client_for(kan))
    assert from_jira["key"] == f"KAN-{n}"
    assert {**from_jira, "key": src} == from_file


def test_labels_dropped_and_product_override(kan, cfg, client_for):
    s = js.read_one(cfg, "KAN-4", knowledge_root=KNOW, client=client_for(kan))
    assert s["page_labels"] == ["login"] and s["product"] == "Aurora"
    raw_cfg = cfg.with_overrides({"jira": {"product": None, "drop_labels": []}})
    with pytest.raises(rs.InputStop) as e:  # 'aurora' is then taken as the page label
        js.read_one(raw_cfg, "KAN-4", knowledge_root=KNOW, client=client_for(kan))
    assert "aurora" in e.value.question


def test_custom_ac_field_wins_over_description_section(kan, cfg, client_for):
    issue = copy.deepcopy(kan["KAN-7"])
    issue["fields"]["customfield_10100"] = {"type": "doc", "content": [_olist(["Only AC [RI-SP-1]"])]}
    names = {**NAMES, "customfield_10100": "Acceptance Criteria"}
    s = js.read_one(cfg, "KAN-7", knowledge_root=KNOW, client=client_for({"KAN-7": issue}, names=names))
    assert [a["text"] for a in s["acceptance_criteria"]] == ["Only AC [RI-SP-1]"]
    assert len(s["open_questions"]) == 7  # still from the Description section


def test_no_acs_stops_with_question(kan, cfg, client_for):
    issue = copy.deepcopy(kan["KAN-8"])
    issue["fields"]["description"]["content"] = issue["fields"]["description"]["content"][:2]
    with pytest.raises(rs.InputStop) as e:
        js.read_one(cfg, "KAN-8", knowledge_root=KNOW, client=client_for({"KAN-8": issue}))
    assert e.value.reason == "no acceptance criteria"


# ------------------------------------------------------------------ client
def test_search_follows_pages_and_uses_configured_jql(kan, cfg, client_for):
    c = client_for(kan, page_size=2)
    assert js.story_keys(cfg, client=c) == ["KAN-4", "KAN-5", "KAN-6", "KAN-7", "KAN-8"]
    calls = c.s.calls
    assert len(calls) == 3 and all(u.endswith("/rest/api/3/search/jql") for u, _ in calls)
    assert calls[0][1]["jql"] == "project = KAN AND labels = aurora ORDER BY key"
    assert calls[1][1]["nextPageToken"] == "2"
    stories = js.read_jql(cfg, "project = KAN", knowledge_root=KNOW, client=client_for(kan))
    assert list(stories) == list(kan)


def test_default_jql_from_project_key(cfg):
    assert js.default_jql(cfg.with_overrides({"jira": {"jql": None}})) == "project = KAN ORDER BY key"
    with pytest.raises(js.JiraError):
        js.default_jql(cfg.with_overrides({"jira": {"jql": None, "project_key": None}}))


def test_issue_request_shape(kan, cfg, client_for):
    c = client_for(kan)
    js.read_one(cfg, "KAN-5", knowledge_root=KNOW, client=c)
    url, params = c.s.calls[0]
    assert url == "https://example.atlassian.net/rest/api/3/issue/KAN-5"
    assert params["expand"] == "names" and "description" in params["fields"].split(",")
    assert c.s.auth == ("someone@example.com", TOKEN)


@pytest.mark.parametrize("status", [401, 403])
def test_auth_error_message_has_no_secret(status, kan, cfg, client_for):
    with pytest.raises(js.JiraError) as e:
        js.read_one(cfg, "KAN-4", knowledge_root=KNOW, client=client_for(kan, status=status))
    assert str(status) in str(e.value) and TOKEN not in str(e.value) and "someone@" not in str(e.value)


def test_unknown_key_is_story_not_found(kan, cfg, client_for):
    with pytest.raises(js.StoryNotFound):
        js.read_one(cfg, "KAN-99", knowledge_root=KNOW, client=client_for(kan))


def test_missing_secrets_raise_jira_error(monkeypatch, cfg):
    monkeypatch.setattr(C, "_ENV_LOADED", True)
    for v in ("JIRA_URL", "JIRA_ID", "JIRA_API_TOKEN"):
        monkeypatch.delenv(v, raising=False)
    with pytest.raises(js.JiraError, match="JIRA_URL"):
        js.client_from_config(cfg)


def test_secrets_come_from_env_and_are_redacted(monkeypatch, cfg):
    monkeypatch.setattr(C, "_ENV_LOADED", True)
    monkeypatch.setenv("JIRA_URL", "https://example.atlassian.net")
    monkeypatch.setenv("JIRA_ID", "someone@example.com")
    monkeypatch.setenv("JIRA_API_TOKEN", TOKEN)
    try:
        c = js.client_from_config(cfg)
        assert c.s.auth == ("someone@example.com", TOKEN)
        line = redact(f"user someone@example.com token {TOKEN}")
        assert TOKEN not in line and "someone@example.com" not in line
    finally:
        clear_secrets()


# ------------------------------------------------------------------ source switch
def test_shipped_defaults_are_jira_and_qmetry():
    import yaml
    from testcase_gen.tests.conftest import PKG
    shipped = yaml.safe_load((PKG / "config" / "agent.yaml").read_text(encoding="utf-8"))
    assert shipped["input"]["source"] == "jira" and shipped["output"]["target"] == "qmetry"
    assert shipped["jira"]["project_key"] == "KAN"
    assert shipped["storage"]["backend"] == "postgres"          # shipped default since 2026-12-11
    assert shipped["jira"]["jql"] == "project = KAN AND labels = aurora ORDER BY key"


def test_file_source_fallback_still_works():
    cfg = C.load_config().with_overrides({"input": {"source": "file"}})
    assert pipeline.story_source(cfg) == "file"
    assert pipeline.story_keys(cfg) == ["AUR-201", "AUR-202", "AUR-203", "AUR-204", "AUR-205"]
    s = pipeline.read_story(cfg, "AUR-203", knowledge_root=KNOW)
    assert s["key"] == "AUR-203" and len(s["acceptance_criteria"]) == 9


def test_jira_source_dispatch(monkeypatch, kan, cfg, client_for):
    monkeypatch.setattr(js, "client_from_config", lambda _cfg, session=None: client_for(kan))
    assert pipeline.story_keys(cfg)[:2] == ["KAN-4", "KAN-5"]
    assert pipeline.read_story(cfg, "KAN-6", knowledge_root=KNOW)["summary"].startswith("Review at-risk SKUs")


def test_bad_source_rejected():
    with pytest.raises(ValueError):
        pipeline.story_source(C.load_config().with_overrides({"input": {"source": "excel"}}))


def test_cli_source_and_jql_flags():
    from testcase_gen.run import _cfg, build_parser
    a = build_parser().parse_args(["generate", "--story", "KAN-4", "--source", "jira"])
    assert pipeline.story_source(_cfg(a)) == "jira"
    a = build_parser().parse_args(["generate", "--all", "--jql", "project = KAN"])
    assert pipeline.story_source(_cfg(a)) == "jira" and a.jql == "project = KAN"
    a = build_parser().parse_args(["generate", "--story", "AUR-201"])
    assert pipeline.story_source(_cfg(a)) == "file"


def test_cli_stops_cleanly_on_jira_error(monkeypatch, capsys):
    from testcase_gen import cli
    from testcase_gen.run import _cfg, build_parser

    def boom(cfg, jql=None):
        raise js.JiraError("Jira refused the request (HTTP 401)")
    monkeypatch.setattr(pipeline, "story_keys", boom)
    args = build_parser().parse_args(["generate", "--all", "--source", "jira"])
    assert cli.cmd_generate(args, _cfg(args)) == 2
    assert "STOPPED: Jira refused" in capsys.readouterr().out


# ------------------------------------------------------------------ old AUR keys (eval / gold set)
def test_key_map_inline_and_file(tmp_path):
    cfg = C.load_config().with_overrides({"jira": {"key_map_file": str(tmp_path / "missing.json")}})
    assert js.story_key_map(cfg)["AUR-201"] == "KAN-4"           # inline fallback
    f = tmp_path / "map.json"
    f.write_text(json.dumps({"AUR-201": "KAN-40"}), encoding="utf-8")
    cfg = C.load_config().with_overrides({"jira": {"key_map_file": str(f)}})
    assert js.story_key_map(cfg)["AUR-201"] == "KAN-40" and js.story_key_map(cfg)["AUR-205"] == "KAN-8"


def test_old_key_is_fetched_from_jira_but_keeps_its_name(monkeypatch, kan, cfg, client_for):
    seen = []

    def fake_client(_cfg, session=None):
        c = client_for(kan)
        real = c.issue
        c.issue = lambda key, *a, **k: (seen.append(key), real(key, *a, **k))[1]
        return c
    monkeypatch.setattr(js, "client_from_config", fake_client)
    s = pipeline.read_story(cfg, "AUR-203", knowledge_root=KNOW)
    f = pipeline.read_story(cfg.with_overrides({"input": {"source": "file"}}), "AUR-203", knowledge_root=KNOW)
    assert seen == ["KAN-6"] and s["key"] == "AUR-203"
    assert s["acceptance_criteria"] == f["acceptance_criteria"] and s["page_labels"] == f["page_labels"]


def test_eval_maps_jira_keys_back_to_gold_keys(monkeypatch, cfg, tmp_path):
    from testcase_gen.eval import compare_gold as cg
    monkeypatch.setattr(pipeline, "story_keys", lambda c: ["KAN-4", "KAN-8", "KAN-99"])
    monkeypatch.setattr(cg, "fresh_knowledge", lambda c, p: tmp_path / "k")
    got = []
    monkeypatch.setattr(pipeline, "generate", lambda key, c: got.append(key))
    monkeypatch.setattr(pipeline, "export_results", lambda r, c: [])
    try:
        cg.generate_run(cfg, tmp_path / "run")
    except Exception:
        pass                                    # later steps need real results; only the keys matter here
    assert got == ["AUR-201", "AUR-205", "KAN-99"]


def test_cli_target_flag():
    from testcase_gen.agent import qmetry
    from testcase_gen.run import _cfg, build_parser
    a = build_parser().parse_args(["generate", "--story", "KAN-4", "--target", "disk"])
    assert qmetry.target(_cfg(a)) == "disk"
    a = build_parser().parse_args(["generate", "--story", "KAN-4", "--target", "qmetry", "--source", "file"])
    assert qmetry.target(_cfg(a)) == "qmetry" and pipeline.story_source(_cfg(a)) == "file"
