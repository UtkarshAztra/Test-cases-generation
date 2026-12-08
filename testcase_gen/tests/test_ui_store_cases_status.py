"""UI storage, case rules and story status (offline)."""
import json
import shutil

import pytest

from testcase_gen.agent import config as C
from testcase_gen.agent import qmetry as Q
from testcase_gen.agent import rules, schemas
from testcase_gen.tests.conftest import PKG
from testcase_gen.tests.test_qmetry import FakeQMetry, _case, env  # noqa: F401
from testcase_gen.ui import cases as K
from testcase_gen.ui import push as P
from testcase_gen.ui import status as T
from testcase_gen.ui import store as S
from testcase_gen.ui.errors import ApiError

KEY = "AUR-205"


@pytest.fixture
def cfg(tmp_path):
    kroot = tmp_path / "knowledge"
    shutil.copytree(PKG / "knowledge", kroot)
    over = {"output": {"target": "qmetry"}, "ui": {"push_enabled": True},
            "qmetry": {"priority_map": {"Critical": "Blocker"}, "status_map": {"New": "To Do"}}}
    return C.load_config(overrides=over).with_paths(out=tmp_path / "out", knowledge=kroot)


def _file(cases):
    return {"story": KEY, "story_summary": "Approve all", "generated": "2026-12-01", "page_model": {},
            "acceptance_criteria": {"AC1": "a", "AC2": "b"}, "test_cases": cases}


def _good_case(n):
    c = _case(KEY, n)
    c["category"], c["module"], c["ui_test_types"] = "Functional", "Supply Protection", ["Functional (UI behaviour)"]
    return c


# ---------------------------------------------------------------- store
def test_save_keeps_history_and_validates(cfg):
    v1 = S.save_testcases(cfg, KEY, _file([_good_case(1)]), "agent")
    assert S.load_testcases(cfg, KEY)["ui"]["version"] == v1
    d = S.load_testcases(cfg, KEY)
    d["test_cases"][0]["summary"] = "New summary"
    v2 = S.save_testcases(cfg, KEY, d, "edit")
    assert v2 != v1 and len(list((cfg.out_dir / KEY / "history").glob("*.json"))) == 1
    assert S.content_version(d["test_cases"]) == v2
    assert Q.load_cases(cfg.out_dir, [KEY])[0]["summary"] == "New summary"   # main still reads it
    with pytest.raises(ApiError) as e:
        S.save_testcases(cfg, KEY, {"story": KEY}, "edit")
    assert e.value.http == 422


@pytest.mark.parametrize("bad", ["../x", "AUR-205/../..", "", "aur-1"])
def test_bad_keys_rejected(cfg, bad):
    with pytest.raises(ApiError):
        S.testcases_path(cfg, bad)


# ---------------------------------------------------------------- case rules
def test_new_case_defaults_are_valid(cfg):
    settings = rules.load_settings()
    saved = [_good_case(1), _good_case(2)]
    new = {"id": "tmp-1", "summary": "Check the count", "priority": "High", "covers": ["AC1"],
           "steps": [{"step_description": "Open page", "expected_outcome": "Count shows"}]}
    out, gone = K.merge(KEY, saved, saved + [new], [], story={"page_labels": ["supply-protection"]},
                        settings=settings, kn_root=cfg.knowledge_dir)
    c = out[-1]
    reg = json.loads((PKG / "knowledge" / "decisions" / "id_registry.json").read_text(encoding="utf-8"))
    assert c["id"] == f"{KEY}-TC{max(2, reg.get(KEY, 0)) + 1:02d}"      # max(cases, registry) + 1
    assert schemas.validate("test_case", c) == [] and K.problems([c], settings) == []
    assert Q.TEST_ID_RE.search(c["description"]).group(1) == c["id"]
    assert c["estimated_minutes"] == 1 and gone == []


def test_ids_never_reused(cfg):
    settings = rules.load_settings()
    saved = [_good_case(1)]
    a, _ = K.merge(KEY, saved, saved + [{"summary": "x", "covers": ["AC1"],
                                          "steps": [{"step_description": "a", "expected_outcome": "b"}]}],
                   [], story=None, settings=settings, kn_root=cfg.knowledge_dir)
    first_new = a[-1]["id"]
    b, gone = K.merge(KEY, a, [a[0]], [first_new], story=None, settings=settings, kn_root=cfg.knowledge_dir)
    assert gone == [first_new]
    c, _ = K.merge(KEY, b, b + [{"summary": "y", "covers": ["AC1"],
                                 "steps": [{"step_description": "a", "expected_outcome": "b"}]}],
                   [], story=None, settings=settings, kn_root=cfg.knowledge_dir)
    assert c[-1]["id"] != first_new


def test_read_only_fields_ignored_and_problems(cfg):
    settings = rules.load_settings()
    saved = [_good_case(1)]
    inc = dict(saved[0], module="Hacked", labels=["evil"], steps=[
        {"step_description": "Do", "expected_outcome": "See"}, {"step_description": "Do 2", "expected_outcome": ""}])
    out, _ = K.merge(KEY, saved, [inc], [], story=None, settings=settings, kn_root=cfg.knowledge_dir)
    assert out[0]["module"] == "Supply Protection" and out[0]["labels"] == saved[0]["labels"]
    assert [s["step_no"] for s in out[0]["steps"]] == [1, 2]
    pr = K.problems(out, settings)
    assert [p["path"] for p in pr] == ["steps[1].expected_outcome"]


def test_forgotten_case_is_kept(cfg):
    settings = rules.load_settings()
    saved = [_good_case(1), _good_case(2)]
    out, gone = K.merge(KEY, saved, [saved[0]], [], story=None, settings=settings, kn_root=cfg.knowledge_dir)
    assert [c["id"] for c in out] == [saved[0]["id"], saved[1]["id"]] and gone == []


def test_notes_report_uncovered_acs(cfg):
    n = K.notes([_good_case(1)], {"AC1": "a", "AC2": "b"}, None, rules.load_settings())
    assert any(x["kind"] == "coverage" and "AC2" in x["detail"] for x in n)


# ---------------------------------------------------------------- status
def _row(**kw):
    return {"key": "KAN-8", "internal_key": KEY, "input_stop": None, "jira_updated": "2026-11-01T00:00:00", **kw}


def test_status_each_state(cfg, env):
    assert T.story_status(cfg, _row())["status"] == "none"
    assert T.story_status(cfg, _row(input_stop={"reason": "x", "question": "y"}))["status"] == "needs_input"
    assert T.story_status(cfg, _row(), last={"kind": "generate", "state": "failed"})["status"] == "failed"
    assert T.story_status(cfg, _row(), job={"kind": "generate", "state": "running", "step_label": "Planning"}) \
        ["status_text"] == "Generating… Planning"
    S.save_testcases(cfg, KEY, _file([_good_case(1), _good_case(2)]), "agent")
    s = T.story_status(cfg, _row())
    assert (s["status"], s["status_text"], s["uncommitted"]) == ("draft", "Draft (2 cases)", 2)
    assert T.story_status(cfg, _row(), job={"kind": "commit", "state": "running"})["status"] == "committing"
    fake = FakeQMetry()
    cl = Q.client_from_config(cfg, session=fake, allow_writes=True)
    pv = P.preview_story(cfg, KEY, client=cl, jira_exists=None)
    P.commit_story(cfg, KEY, pv["code"], True, client=cl, jira_exists=None)
    assert T.story_status(cfg, _row())["status"] == "committed"
    d = S.load_testcases(cfg, KEY)
    d["test_cases"][0]["summary"] = "Changed"
    S.save_testcases(cfg, KEY, d, "edit")
    s = T.story_status(cfg, _row())
    assert (s["status"], s["status_text"]) == ("draft", "Draft (1 changed)")
    assert T.story_status(cfg, _row(jira_updated="2099-01-01T00:00:00"))["stale"] is True
