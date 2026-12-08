"""UI background jobs: generation through the real pipeline with a fake LLM, and commit with a fake QMetry."""
import json
import shutil
import time

import pytest

from testcase_gen.agent import config as C
from testcase_gen.agent import qmetry as Q
from testcase_gen.tests.conftest import PKG
from testcase_gen.tests.test_pipeline import fake_for
from testcase_gen.tests.test_qmetry import FakeQMetry, env  # noqa: F401
from testcase_gen.ui import jobs as J
from testcase_gen.ui import push as P
from testcase_gen.ui import store as S
from testcase_gen.ui.errors import ApiError

KEY, JKEY = "AUR-205", "KAN-8"


@pytest.fixture
def cfg(tmp_path):
    kroot = tmp_path / "knowledge"
    shutil.copytree(PKG / "knowledge", kroot)
    over = {"llm": {"provider": "fake"}, "output": {"target": "qmetry"}, "ui": {"push_enabled": True},
            "qmetry": {"priority_map": {"Critical": "Blocker"}, "status_map": {"New": "To Do"},
                       "create_missing_labels": True}}
    return C.load_config(overrides=over).with_paths(out=tmp_path / "out", knowledge=kroot)


def wait(reg, jid, timeout=60):
    t = time.time()
    while time.time() - t < timeout:
        j = reg.get(jid)
        if j["state"] not in ("queued", "running"):
            return j
        time.sleep(0.05)
    raise AssertionError("job did not finish")


class Slow:
    def __init__(self, inner, delay=0.3):
        self.inner, self.delay = inner, delay

    def chat(self, *a, **kw):
        time.sleep(self.delay)
        return self.inner.chat(*a, **kw)


class StepRecorder(J.ProgressAdapter):
    seen: list = []

    def chat(self, messages, **kw):
        StepRecorder.seen.append(kw.get("step"))
        return super().chat(messages, **kw)


def test_generate_done_with_steps_and_files(cfg, monkeypatch):
    StepRecorder.seen = []
    monkeypatch.setattr(J, "ProgressAdapter", StepRecorder)
    reg = J.JobRegistry(cfg, adapter_factory=lambda c: fake_for(KEY))
    j = wait(reg, reg.start_generate(JKEY, KEY)["job_id"])
    assert j["state"] == "done", j["error"]
    assert {"page_model", "map_ui", "plan", "write", "reviewer"} <= set(StepRecorder.seen)
    assert j["step"] == "export" and j["result"]["case_count"] == len(j["cases_so_far"]) > 0
    for f in (f"{KEY}-testcases.json", f"{KEY}-review.md", f"{KEY}-testcases.xlsx"):
        assert (cfg.out_dir / KEY / f).exists(), f
    d = S.load_testcases(cfg, KEY)
    assert d["ui"]["source"] == "agent" and not (cfg.out_dir / KEY / "history").exists()
    assert json.loads(S.jobs_path(cfg).read_text(encoding="utf-8"))[KEY]["state"] == "done"


def test_input_stop_is_stopped_with_question(cfg, tmp_path):
    src = json.loads(cfg.path("stories").read_text(encoding="utf-8"))
    for i in src["issues"]:
        if i["key"] == KEY:
            i["fields"]["labels"] = []
    p = tmp_path / "stories.json"
    p.write_text(json.dumps(src), encoding="utf-8")
    reg = J.JobRegistry(cfg.with_paths(stories=p), adapter_factory=lambda c: fake_for(KEY))
    j = wait(reg, reg.start_generate(JKEY, KEY)["job_id"])
    assert j["state"] == "stopped" and j["error"]["code"] == "INPUT_STOP" and "label" in j["error"]["question"]


def test_cancel_and_one_job_per_story(cfg):
    reg = J.JobRegistry(cfg, adapter_factory=lambda c: Slow(fake_for(KEY)))
    jid = reg.start_generate(JKEY, KEY)["job_id"]
    with pytest.raises(ApiError) as e:
        reg.start_generate(JKEY, KEY)
    assert e.value.code == "JOB_RUNNING" and e.value.http == 409
    reg.cancel(jid)
    assert wait(reg, jid)["state"] == "cancelled"
    assert not (cfg.out_dir / KEY / f"{KEY}-testcases.json").exists()


def test_failed_step_and_restart_recovery(cfg):
    reg = J.JobRegistry(cfg, adapter_factory=lambda c: Slow(fake_for(KEY), 0))
    store_state = {"job_id": "gen-x", "kind": "generate", "key": JKEY, "internal_key": "AUR-204", "state": "running"}
    S.save_job_state(cfg, store_state)
    reg2 = J.JobRegistry(cfg, adapter_factory=lambda c: fake_for(KEY))
    assert reg2.last_for("AUR-204")["state"] == "failed" and reg2.last_for("AUR-204")["error"]["code"] == "INTERRUPTED"
    from testcase_gen.agent.llm import FakeAdapter
    reg3 = J.JobRegistry(cfg, adapter_factory=lambda c: FakeAdapter())   # nothing queued -> step fails
    j = wait(reg3, reg3.start_generate(JKEY, KEY)["job_id"])
    assert j["state"] == "failed" and j["error"]["code"] in ("STEP_FAILED", "INTERNAL")
    del reg


def test_commit_job_items_from_log(cfg, env):
    from testcase_gen.tests.test_qmetry import _case, _write_story
    _write_story(cfg.out_dir, KEY, [_case(KEY, i) for i in (1, 2)])
    fake = FakeQMetry()
    cl = Q.client_from_config(cfg, session=fake, allow_writes=True)
    reg = J.JobRegistry(cfg, qmetry_client=cl, jira_exists=None)
    pv = P.preview_story(cfg, KEY, client=cl, jira_exists=None)
    j = wait(reg, reg.start_commit(JKEY, KEY, pv["code"], pv)["job_id"])
    assert j["state"] == "done" and [i["state"] for i in j["items"]] == ["ok", "ok"]
    assert all(i["qmetry_key"].startswith("KAN-TC-") for i in j["items"])
    # a stale code: refused, nothing written, items failed
    n = len(fake.writes())
    j2 = wait(reg, reg.start_commit(JKEY, KEY, "badcode000", pv)["job_id"])
    assert j2["state"] == "failed" and j2["error"]["code"] == "PREVIEW_INVALID" and len(fake.writes()) == n
