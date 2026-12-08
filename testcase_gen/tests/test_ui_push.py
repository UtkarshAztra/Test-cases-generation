"""UI preview / approved commit on top of agent/qmetry (in-memory fake QMetry, nothing real called)."""
import json

import pytest

from testcase_gen.agent import config as C
from testcase_gen.agent import qmetry as Q
from testcase_gen.tests.test_qmetry import API_KEY, FakeQMetry, _case, _write_story, env  # noqa: F401
from testcase_gen.ui import push as P
from testcase_gen.ui.errors import ApiError

STORY = "AUR-205"


def _cfg(tmp_path, push=True, target="qmetry"):
    over = {"output": {"target": target}, "ui": {"push_enabled": push},
            "qmetry": {"priority_map": {"Critical": "Blocker"}, "status_map": {"New": "To Do"},
                       "create_missing_labels": True}}
    return C.load_config(overrides=over).with_paths(out=tmp_path / "out")


def _setup(tmp_path, push=True, target="qmetry", n=3):
    cfg = _cfg(tmp_path, push, target)
    _write_story(tmp_path / "out", STORY, [_case(STORY, i) for i in range(1, n + 1)])
    fake = FakeQMetry()
    return cfg, fake, Q.client_from_config(cfg, session=fake, allow_writes=True)


def _audit(cfg):
    p = cfg.out_dir / STORY / "commit-log.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []


def test_preview_is_read_only_and_matches_main(tmp_path, env):
    cfg, fake, cl = _setup(tmp_path)
    pv = P.preview_story(cfg, STORY, client=cl, jira_exists=None)
    assert fake.writes() == []
    assert pv["code"] == Q.preview(cfg, stories=[STORY], client=cl, jira_exists=None).code
    assert pv["counts"] == {"create": 3, "update": 0, "skip": 0} and pv["push_enabled"] is True
    assert {i["story"] for i in pv["items"]} == {"KAN-8"}       # linked to the Jira key


def test_approve_must_be_true(tmp_path, env):
    cfg, fake, cl = _setup(tmp_path)
    code = P.preview_story(cfg, STORY, client=cl, jira_exists=None)["code"]
    for bad in (False, None, "yes", 1):
        with pytest.raises(ApiError) as e:
            P.commit_story(cfg, STORY, code, bad, client=cl, jira_exists=None)
        assert e.value.code == "APPROVAL_REQUIRED"
    assert fake.writes() == []


@pytest.mark.parametrize("push,target", [(False, "qmetry"), (True, "disk")])
def test_push_off_is_dry_run(tmp_path, env, push, target):
    cfg, fake, cl = _setup(tmp_path, push=push, target=target)
    code = P.preview_story(cfg, STORY, client=cl, jira_exists=None)["code"]
    r = P.commit_story(cfg, STORY, code, True, client=cl, jira_exists=None)
    assert r["dry_run"] is True and fake.writes() == []
    assert [a["action"] for a in _audit(cfg)][-2:] == ["approved", "dry_run"]


def test_commit_then_nothing_to_send_then_one_update(tmp_path, env):
    cfg, fake, cl = _setup(tmp_path)
    code = P.preview_story(cfg, STORY, client=cl, jira_exists=None)["code"]
    lines = []
    r = P.commit_story(cfg, STORY, code, True, client=cl, jira_exists=None, log=lines.append)
    assert r == {"dry_run": False, "created": 3, "updated": 0, "skipped": 0}
    assert len(fake.cases) == 3 and sum(f"created {STORY}-TC" in x for x in lines) == 3
    data = json.loads((cfg.out_dir / STORY / f"{STORY}-testcases.json").read_text(encoding="utf-8"))
    st = P.case_states(cfg, STORY, data["test_cases"])
    assert {v["state"] for v in st.values()} == {"committed"} and all(v["qmetry_key"] for v in st.values())
    assert P.preview_story(cfg, STORY, client=cl, jira_exists=None)["counts"] == {"create": 0, "update": 0, "skip": 3}
    # edit one case -> changed -> one update, no new case
    data["test_cases"][1]["summary"] = "Edited summary"
    _write_story(cfg.out_dir, STORY, data["test_cases"])
    assert P.case_states(cfg, STORY, data["test_cases"])[f"{STORY}-TC02"]["state"] == "changed"
    pv = P.preview_story(cfg, STORY, client=cl, jira_exists=None)
    assert pv["counts"] == {"create": 0, "update": 1, "skip": 2}
    P.commit_story(cfg, STORY, pv["code"], True, client=cl, jira_exists=None)
    assert len(fake.cases) == 3


def test_stale_code_refused(tmp_path, env):
    cfg, fake, cl = _setup(tmp_path)
    code = P.preview_story(cfg, STORY, client=cl, jira_exists=None)["code"]
    _write_story(cfg.out_dir, STORY, [_case(STORY, i, priority="Low") for i in range(1, 4)])  # changed after preview
    n = len(fake.writes())
    with pytest.raises(ApiError) as e:
        P.commit_story(cfg, STORY, code, True, client=cl, jira_exists=None)
    assert e.value.code == "PREVIEW_INVALID" and e.value.http == 409 and len(fake.writes()) == n == 0


def test_bad_key_has_no_secret(tmp_path, env):
    cfg = _cfg(tmp_path)
    _write_story(tmp_path / "out", STORY, [_case(STORY, 1)])
    fake = FakeQMetry()
    cl = Q.QMetryClient("https://qtm.example/rest/api/latest", "wrong-key", session=fake)
    with pytest.raises(ApiError) as e:
        P.preview_story(cfg, STORY, client=cl, jira_exists=None)
    assert e.value.code == "QMETRY_AUTH" and API_KEY not in json.dumps(e.value.body())


def test_no_write_path_in_ui_package():
    import pathlib
    import re
    ui = pathlib.Path(P.__file__).parent
    for f in ui.rglob("*.py"):
        t = f.read_text(encoding="utf-8")
        assert not re.search(r"allow_writes=True|create_case|update_case|replace_steps|link_story", t), f
