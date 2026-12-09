"""QMetry output with a mocked QTM4J Cloud API (in-memory fake server). Nothing real is called."""
from __future__ import annotations

import json
import re

import pytest

from testcase_gen.agent import config as C
from testcase_gen.agent import qmetry as Q
from testcase_gen.agent.trace import clear_secrets, redact
from testcase_gen.tests.conftest import GOLD_DIR

API_KEY = "qm-key-SECRET-1234567890"
BASE = "https://qtm.example/rest/api/latest"


# ------------------------------------------------------------------ fake QMetry

class Resp:
    def __init__(self, status, body=None):
        self.status_code = status
        self._body = body
        self.text = "" if body is None else json.dumps(body)

    def json(self):
        if self._body is None:
            raise ValueError("no body")
        return self._body


class FakeQMetry:
    """Just enough of QTM4J Cloud for the agent: reference data, folders, labels, cases, steps, cycles."""

    def __init__(self, *, labels=(), folders=None, statuses=("To Do", "In Progress", "Done"),
                 priorities=("Blocker", "High", "Medium", "Low"), fail=None):
        self.headers = {}
        self.auth = None
        self.log: list[tuple[str, str, object]] = []
        self.n = 1000
        self.priorities = [{"id": 700 + i, "name": n, "isArchive": False, "isDefault": True} for i, n in enumerate(priorities)]
        self.statuses = [{"id": 800 + i, "name": n, "isArchive": False, "isDefault": True} for i, n in enumerate(statuses)]
        self.labels = [{"id": 900 + i, "name": n} for i, n in enumerate(labels)]
        self.folders = folders if folders is not None else []
        self.cases: dict[str, dict] = {}
        self.cycles: dict[str, dict] = {}
        self.fail = fail or {}
        self.results = [{"id": 31, "name": "Pass", "isDefault": True}, {"id": 32, "name": "Fail", "isDefault": True},
                        {"id": 33, "name": "Blocked", "isDefault": True}, {"id": 34, "name": "Not Executed", "isDefault": True}]

    def _id(self):
        self.n += 1
        return self.n

    def writes(self):
        return [(m, p) for m, p, _ in self.log if not (m == "GET" or p.endswith("/search"))]

    def request(self, method, url, params=None, data=None, timeout=None):
        path = url.split("/rest/api/latest", 1)[1]
        body = json.loads(data) if data else None
        self.log.append((method, path, body))
        if self.headers.get("apiKey") != API_KEY:
            return Resp(401, {"message": "Unauthorized access - Either apiKey is invalid or not passed in header"})
        if (method, path) in self.fail:
            return Resp(*self.fail[(method, path)])
        m = re.fullmatch(r"/projects/(\d+)/(\S+)", path)
        if m and method == "GET":
            return Resp(200, {"priorities": self.priorities, "testcase-statuses": self.statuses, "labels": self.labels,
                              "testcase-folders": {"total": len(self.folders), "data": self.folders},
                              "execution-results": self.results}[m.group(2)])
        if m and method == "POST" and m.group(2) == "labels":
            lab = {"id": self._id(), "name": body["name"]}
            self.labels.append(lab)
            return Resp(201, {"id": lab["id"]})
        if m and method == "POST" and m.group(2) == "testcase-folders":
            f = {"id": self._id(), "name": body["folderName"], "children": []}
            if body["parentId"] == -1:
                self.folders.append(f)
            else:
                self._folder(body["parentId"])["children"].append(f)
            return Resp(201, {"id": f["id"], "name": f["name"]})
        if path == "/testcases/search":
            flt = body["filter"]
            data = [c for c in self.cases.values() if flt.get("folderId") in (None, c["folderId"])]
            start = int(params["startAt"])
            page = data[start:start + int(params["maxResults"])]
            return Resp(200, {"total": len(data), "startAt": start, "data": [
                {"id": c["id"], "key": c["key"], "summary": c["summary"], "description": c["description"],
                 "version": {"versionNo": 1}} for c in page]})
        if path == "/testcases" and method == "POST":
            # real QTM4J create (seen live, 9 Dec 2026): "Supplied estimated time value is invalid. Expected HH:MM:SS"
            if "estimatedTime" in body and not re.fullmatch(r"\d{2}:\d{2}:\d{2}", body["estimatedTime"]):
                return Resp(400, {"errors": ["Supplied estimated time value is invalid. Expected HH:MM:SS"]})
            cid = f"tc{self._id()}"
            self.cases[cid] = {**body, "id": cid, "key": f"KAN-TC-{len(self.cases) + 1}", "links": []}
            return Resp(201, {"id": cid, "key": self.cases[cid]["key"], "versionNo": 1})
        m = re.fullmatch(r"/testcases/(\w+)/versions?/(\d+)(/.*)?", path)
        if m:
            c, rest = self.cases[m.group(1)], m.group(3) or ""
            if method == "PUT" and rest == "":
                # Same rules as the real QTM4J update API (seen live, 9 Dec 2026).
                if "estimatedTime" in body and not re.fullmatch(r"\d{2}:\d{2}:\d{2}", body["estimatedTime"]):
                    return Resp(400, {"errors": ["Supplied estimated time value is invalid. Expected HH:MM:SS"]})
                if "labels" in body and not (body["labels"].get("add") or body["labels"].get("delete")):
                    return Resp(400, {"errors": ["Label add/delete array cannot be null or empty."]})
                c.update({k: v for k, v in body.items() if k != "labels"})
                if "labels" in body:
                    c["labels"] = [x for x in c["labels"] if x not in body["labels"]["delete"]] + body["labels"]["add"]
                return Resp(204)
            if rest == "/teststeps/remove":
                c["steps"] = []
                return Resp(200)
            if rest == "/teststeps":
                c["steps"] = list(body)
                return Resp(201, {"ids": list(range(len(body)))})
            if rest == "/requirements/link":
                c["links"].append(body["filter"]["jql"])
                return Resp(200)
        if path == "/testcycles" and method == "POST":
            cy = f"cy{self._id()}"
            self.cycles[cy] = {"summary": body["summary"], "cases": [], "results": {}}
            return Resp(201, {"id": cy, "key": f"KAN-TR-{len(self.cycles)}"})
        m = re.fullmatch(r"/testcycles/(\w+)/(testcases|testcases/search|testcase-executions/(\d+))", path)
        if m:
            cy = self.cycles[m.group(1)]
            if m.group(2) == "testcases":
                cy["cases"] += [t["id"] for t in body["testCases"]]
                return Resp(200)
            if m.group(2) == "testcases/search":
                return Resp(200, {"total": len(cy["cases"]), "data": [
                    {"id": t, "testCaseExecutionId": 5000 + i} for i, t in enumerate(cy["cases"])]})
            cy["results"][int(m.group(3))] = body["executionResultId"]
            return Resp(204)
        return Resp(404, {"message": f"fake: no route {method} {path}"})

    def _folder(self, fid, level=None):
        for f in self.folders if level is None else level:
            if f["id"] == fid:
                return f
            hit = self._folder(fid, f.get("children") or [])
            if hit:
                return hit
        return None


# ------------------------------------------------------------------ fixtures

def _case(story, n, page="supply-protection", priority="High", labels=("functional",), steps=2, req=None):
    cid = f"{story}-TC{n:02d}"
    return {"id": cid, "summary": f"Case {n} of {story}", "priority": priority, "status": "New", "owner": "",
            "labels": [page, *labels], "category": "Functional", "estimated_minutes": 2,
            "module": "Supply Protection", "requirement_id": req or story, "covers": ["AC1"], "ui_test_types": ["Functional"],
            "description": f"Test ID: {cid}\nGoal: does thing {n}.\nPreconditions: signed in.",
            "description_parts": {"goal": f"does thing {n}.", "preconditions": "Signed in as TEST_USER."},
            "steps": [{"step_no": i + 1, "step_description": f"Do {i + 1}", "input_data": "x" if i == 0 else "",
                       "expected_outcome": f"Sees {i + 1}"} for i in range(steps)]}


def _write_story(out, story, cases):
    d = out / story
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{story}-testcases.json").write_text(json.dumps({"story": story, "test_cases": cases}), encoding="utf-8")


def _cfg(tmp_path, **qm):
    over = {"output": {"target": qm.pop("target", "qmetry")},
            "qmetry": {"priority_map": {"Critical": "Blocker"}, "status_map": {"New": "To Do"},
                       "create_missing_labels": True, **qm}}
    return C.load_config(overrides=over).with_paths(out=tmp_path / "out")


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setattr(C, "_ENV_LOADED", True)
    monkeypatch.setenv("QMETRY_BASE_URL", BASE)
    monkeypatch.setenv("QMETRY_API_KEY", API_KEY)
    for n in ("JIRA_URL", "JIRA_ID", "JIRA_API_TOKEN"):
        monkeypatch.delenv(n, raising=False)
    yield
    clear_secrets()


def _client(cfg, fake, writes=False):
    return Q.client_from_config(cfg, session=fake, allow_writes=writes)


def _setup(tmp_path, cases_by_story=None, **qm):
    cfg = _cfg(tmp_path, **qm)
    out = tmp_path / "out"
    for story, cases in (cases_by_story or {"KAN-8": [_case("KAN-8", 1), _case("KAN-8", 2, priority="Critical")],
                                            "KAN-4": [_case("KAN-4", 1, page="login")]}).items():
        _write_story(out, story, cases)
    return cfg


# ------------------------------------------------------------------ config / defaults

def test_disk_target_fallback():
    cfg = C.load_config().with_overrides({"output": {"target": "disk"}})
    assert Q.target(cfg) == "disk"
    assert cfg.qmetry.project_key == "KAN" and cfg.qmetry.results.enabled is False


def test_bad_target_rejected(tmp_path):
    with pytest.raises(ValueError):
        Q.target(_cfg(tmp_path, target="cloud"))


def test_field_mapping(tmp_path):
    cfg = _cfg(tmp_path)
    f = Q.fields_for(_case("KAN-8", 3, priority="Critical"), cfg)
    assert f["summary"] == "Case 3 of KAN-8" and f["priority"] == "Blocker" and f["status"] == "To Do"
    assert f["precondition"] == "Signed in as TEST_USER." and f["description"].startswith("Test ID: KAN-8-TC03")
    assert f["labels"] == ["supply-protection", "functional"]
    assert f["steps"][0] == {"stepDetails": "Do 1", "testData": "x", "expectedResult": "Sees 1"}


@pytest.mark.parametrize("minutes, hms", [(6, "00:06:00"), (75, "01:15:00"), (60, "01:00:00"), (1, "00:01:00"),
                                          (600, "10:00:00"), ("6", "00:06:00"), (6.4, "00:06:00"),
                                          (0, None), (None, None), ("", None), (-5, None), ("abc", None)])
def test_estimated_minutes_to_hms(minutes, hms):
    assert Q.estimated_hms(minutes) == hms


def test_estimated_time_in_fields_only_when_set(tmp_path):
    cfg = _cfg(tmp_path)
    c = _case("KAN-8", 1)
    c["estimated_minutes"] = 75
    assert Q.fields_for(c, cfg)["estimatedTime"] == "01:15:00"
    for empty in (None, 0, ""):
        c["estimated_minutes"] = empty
        assert "estimatedTime" not in Q.fields_for(c, cfg)
    del c["estimated_minutes"]
    assert "estimatedTime" not in Q.fields_for(c, cfg)


def test_estimated_time_sent_on_create_and_added_on_update(tmp_path, env):
    """Cases pushed before estimated time was sent show as 'update' and get it, without duplicates."""
    old = _case("KAN-4", 1, page="login")
    old.pop("estimated_minutes")
    _write_story(tmp_path / "out", "KAN-4", [old])
    cfg = _cfg(tmp_path)
    fake = FakeQMetry()
    _push(cfg, fake)
    (c,) = fake.cases.values()
    assert "estimatedTime" not in c
    creates = [b for m, p, b in fake.log if m == "POST" and p == "/testcases"]
    assert "estimatedTime" not in creates[0]

    _write_story(tmp_path / "out", "KAN-4", [_case("KAN-4", 1, page="login")])     # estimated_minutes: 2
    new = _case("KAN-8", 1)
    new["estimated_minutes"] = 75
    _write_story(tmp_path / "out", "KAN-8", [new])
    plan = Q.preview(cfg, client=_client(cfg, fake), jira_exists=None)
    assert plan.counts() == {"create": 1, "update": 1, "skip": 0}
    done = _push(cfg, fake)
    assert done["created"] == 1 and done["updated"] == 1 and len(fake.cases) == 2
    puts = [b for m, p, b in fake.log if m == "PUT"]
    assert puts[-1]["estimatedTime"] == "00:02:00"         # update: HH:MM:SS
    assert "labels" not in puts[-1]                         # labels unchanged: QMetry refuses empty add/delete
    creates = [b for m, p, b in fake.log if m == "POST" and p == "/testcases"]
    assert creates[-1]["estimatedTime"] == "01:15:00"      # create: HH:MM:SS too (HH:MM gets HTTP 400)
    assert {c["estimatedTime"] for c in fake.cases.values()} == {"00:02:00", "01:15:00"}
    assert Q.preview(cfg, client=_client(cfg, fake), jira_exists=None).counts() == {"create": 0, "update": 0, "skip": 2}


def test_folder_and_story_map(tmp_path):
    cfg = _cfg(tmp_path)
    assert Q.folder_for(_case("KAN-4", 1, page="login"), cfg) == ["Aurora", "Login"]
    assert Q.folder_for(_case("KAN-8", 1), cfg) == ["Aurora", "Supply Protection"]
    assert Q.folder_for(_case("KAN-8", 1, page="home"), cfg) is None
    assert Q.story_key_for(_case("AUR-201", 1, page="login"), cfg) == "KAN-4"
    assert Q.story_key_for(_case("KAN-8", 1), cfg) == "KAN-8"


# ------------------------------------------------------------------ preview (read-only)

def test_preview_is_read_only_and_reports(tmp_path, env):
    cfg = _setup(tmp_path)
    fake = FakeQMetry()
    plan = Q.preview(cfg, client=_client(cfg, fake), jira_exists=None)
    assert fake.writes() == []
    assert plan.counts() == {"create": 3, "update": 0, "skip": 0}
    assert plan.folders_to_create == ["Aurora", "Aurora/Login", "Aurora/Supply Protection"]
    assert plan.labels_to_create == ["functional", "login", "supply-protection"]
    assert plan.problems == []
    text = plan.render()
    assert "Cases: 3" in text and "Aurora/Supply Protection: 2 case(s)" in text and plan.code in text
    assert API_KEY not in text


def test_mismatches_shown_with_fixes(tmp_path, env):
    cfg = _setup(tmp_path, priority_map=None, status_map=None, create_missing_labels=False)
    plan = Q.preview(cfg, client=_client(cfg, FakeQMetry()), jira_exists=None)
    kinds = {p["kind"]: p for p in plan.problems}
    assert set(kinds) == {"priority", "status", "labels"}
    assert "Critical: Blocker" in kinds["priority"]["fix"] and kinds["priority"]["cases"] == ["KAN-8-TC02"]
    assert "New: To Do" in kinds["status"]["fix"] and len(kinds["status"]["cases"]) == 3
    assert "create_missing_labels: true" in kinds["labels"]["fix"]
    assert "PROBLEMS (3)" in plan.render()


def test_existing_labels_not_recreated(tmp_path, env):
    cfg = _setup(tmp_path)
    plan = Q.preview(cfg, client=_client(cfg, FakeQMetry(labels=("functional", "login"))), jira_exists=None)
    assert plan.labels_to_create == ["supply-protection"]


def test_unknown_page_and_story_are_problems(tmp_path, env):
    cfg = _setup(tmp_path, {"AUR-299": [_case("AUR-299", 1, page="home")]})
    plan = Q.preview(cfg, client=_client(cfg, FakeQMetry()), jira_exists=None)
    kinds = {p["kind"] for p in plan.problems}
    assert kinds == {"folder", "story link"}


def test_jira_story_check(tmp_path, env):
    cfg = _setup(tmp_path)
    plan = Q.preview(cfg, client=_client(cfg, FakeQMetry()), jira_exists=lambda k: k != "KAN-4")
    p = [x for x in plan.problems if x["kind"] == "story link"]
    assert p and "KAN-4 was not found" in p[0]["detail"] and p[0]["cases"] == ["KAN-4-TC01"]


def test_no_cases_is_an_error(tmp_path, env):
    cfg = _cfg(tmp_path)
    with pytest.raises(Q.QMetryError, match="no generated test cases"):
        Q.preview(cfg, client=_client(cfg, FakeQMetry()), jira_exists=None)


def test_read_only_client_refuses_writes(tmp_path, env):
    c = _client(_cfg(tmp_path), FakeQMetry())
    with pytest.raises(Q.QMetryError, match="read-only"):
        c.create_case({"projectId": 1, "summary": "x"})


def test_bad_key_message_has_no_secret(tmp_path, env, monkeypatch):
    monkeypatch.setenv("QMETRY_API_KEY", "wrong-key-ABCDEFGH")
    cfg = _setup(tmp_path)
    with pytest.raises(Q.QMetryError) as e:
        Q.preview(cfg, client=_client(cfg, FakeQMetry()), jira_exists=None)
    assert "HTTP 401" in str(e.value) and "wrong-key" not in str(e.value) and BASE not in str(e.value)
    assert redact("key wrong-key-ABCDEFGH") == "key [REDACTED:QMETRY_API_KEY]"


def test_missing_secret(tmp_path, env, monkeypatch):
    monkeypatch.delenv("QMETRY_API_KEY")
    with pytest.raises(Q.QMetryError, match="QMETRY_API_KEY"):
        Q.client_from_config(_cfg(tmp_path))


def test_server_error_is_reported(tmp_path, env):
    cfg = _setup(tmp_path)
    fake = FakeQMetry(fail={("GET", "/projects/10001/labels"): (500, {"message": "Internal server error"})})
    with pytest.raises(Q.QMetryError, match="HTTP 500: Internal server error"):
        Q.preview(cfg, client=_client(cfg, fake), jira_exists=None)


# ------------------------------------------------------------------ push

def test_push_needs_target_qmetry(tmp_path, env):
    cfg = _setup(tmp_path, target="disk")
    fake = FakeQMetry()
    with pytest.raises(Q.NotApproved, match="output.target"):
        Q.push(cfg, approve="x", client=_client(cfg, fake, True), jira_exists=None)
    assert fake.log == []


def test_push_needs_matching_code(tmp_path, env):
    cfg = _setup(tmp_path)
    fake = FakeQMetry()
    with pytest.raises(Q.NotApproved, match="does not match"):
        Q.push(cfg, approve="0000000000", client=_client(cfg, fake, True), jira_exists=None)
    assert fake.writes() == []


def test_push_blocked_by_problems(tmp_path, env):
    cfg = _setup(tmp_path, priority_map=None)
    fake = FakeQMetry()
    code = Q.preview(cfg, client=_client(cfg, fake), jira_exists=None).code
    with pytest.raises(Q.NotApproved, match="problem"):
        Q.push(cfg, approve=code, client=_client(cfg, fake, True), jira_exists=None)
    assert fake.writes() == []


def test_push_creates_folders_labels_cases_links_and_map(tmp_path, env):
    cfg = _setup(tmp_path)
    fake = FakeQMetry(labels=("functional",))
    code = Q.preview(cfg, client=_client(cfg, fake), jira_exists=None).code
    done = Q.push(cfg, approve=code, client=_client(cfg, fake, True), jira_exists=None, log=lambda *a: None)
    assert done["created"] == 3 and done["updated"] == 0
    assert [f["name"] for f in fake.folders] == ["Aurora"]
    assert sorted(f["name"] for f in fake.folders[0]["children"]) == ["Login", "Supply Protection"]
    assert sorted(l["name"] for l in fake.labels) == ["functional", "login", "supply-protection"]
    by_tid = {Q.TEST_ID_RE.search(c["description"]).group(1): c for c in fake.cases.values()}
    c2 = by_tid["KAN-8-TC02"]
    assert c2["priority"] == 700 and c2["status"] == 800          # Blocker, To Do
    assert c2["precondition"] == "Signed in as TEST_USER." and len(c2["steps"]) == 2
    assert c2["steps"][0]["stepDetails"] == "Do 1" and c2["links"] == ["key = KAN-8"]
    assert by_tid["KAN-4-TC01"]["links"] == ["key = KAN-4"]
    sp = next(f for f in fake.folders[0]["children"] if f["name"] == "Supply Protection")
    assert c2["folderId"] == sp["id"]
    m = json.loads((tmp_path / "out" / "qmetry-map.json").read_text(encoding="utf-8"))
    assert set(m["cases"]) == {"KAN-8-TC01", "KAN-8-TC02", "KAN-4-TC01"}
    assert m["cases"]["KAN-8-TC02"]["key"] == c2["key"] and m["cases"]["KAN-8-TC02"]["linked"] is True
    assert API_KEY not in json.dumps(m)


def _push(cfg, fake):
    code = Q.preview(cfg, client=_client(cfg, fake), jira_exists=None).code
    return Q.push(cfg, approve=code, client=_client(cfg, fake, True), jira_exists=None, log=lambda *a: None)


def test_second_push_creates_no_duplicates(tmp_path, env):
    cfg = _setup(tmp_path)
    fake = FakeQMetry()
    _push(cfg, fake)
    plan = Q.preview(cfg, client=_client(cfg, fake), jira_exists=None)
    assert plan.counts() == {"create": 0, "update": 0, "skip": 3} and plan.folders_to_create == []
    n = len(fake.writes())
    done = _push(cfg, fake)
    assert done == {**done, "created": 0, "updated": 0, "skipped": 3}
    assert len(fake.cases) == 3 and len(fake.writes()) == n


def test_changed_case_is_updated_not_duplicated(tmp_path, env):
    cfg = _setup(tmp_path)
    fake = FakeQMetry()
    _push(cfg, fake)
    changed = _case("KAN-8", 1, labels=("negative",), steps=3)
    changed["summary"] = "Case 1 of KAN-8, reworded"
    _write_story(tmp_path / "out", "KAN-8", [changed, _case("KAN-8", 2, priority="Critical")])
    plan = Q.preview(cfg, client=_client(cfg, fake), jira_exists=None)
    assert plan.counts() == {"create": 0, "update": 1, "skip": 2}
    done = _push(cfg, fake)
    assert done["updated"] == 1 and len(fake.cases) == 3
    c = next(c for c in fake.cases.values() if "KAN-8-TC01" in c["description"])
    assert c["summary"] == "Case 1 of KAN-8, reworded" and len(c["steps"]) == 3
    names = {l["id"]: l["name"] for l in fake.labels}
    assert sorted(names[i] for i in c["labels"]) == ["negative", "supply-protection"]
    assert c["status"] == 800 and c["links"] == ["key = KAN-8"]       # status untouched, linked once


def test_skip_mode_leaves_changed_cases(tmp_path, env):
    cfg = _setup(tmp_path, on_existing="skip")
    fake = FakeQMetry()
    _push(cfg, fake)
    _write_story(tmp_path / "out", "KAN-4", [_case("KAN-4", 1, page="login", steps=4)])
    assert Q.preview(cfg, client=_client(cfg, fake), jira_exists=None).counts()["update"] == 0


def test_lost_map_file_still_no_duplicates(tmp_path, env):
    cfg = _setup(tmp_path)
    fake = FakeQMetry()
    _push(cfg, fake)
    (tmp_path / "out" / "qmetry-map.json").unlink()
    plan = Q.preview(cfg, client=_client(cfg, fake), jira_exists=None)
    assert plan.counts() == {"create": 0, "update": 3, "skip": 0}      # found by Test ID in their folders
    _push(cfg, fake)
    assert len(fake.cases) == 3 and (tmp_path / "out" / "qmetry-map.json").exists()


def test_failure_mid_push_keeps_map(tmp_path, env):
    cfg = _setup(tmp_path, {"KAN-8": [_case("KAN-8", 1), _case("KAN-8", 2)]})
    fake = FakeQMetry()
    code = Q.preview(cfg, client=_client(cfg, fake), jira_exists=None).code
    real = fake.request
    calls = {"n": 0}

    def flaky(method, url, **kw):
        if method == "POST" and url.endswith("/testcases"):
            calls["n"] += 1
            if calls["n"] == 2:
                return Resp(500, {"message": "Internal server error"})
        return real(method, url, **kw)
    fake.request = flaky
    with pytest.raises(Q.QMetryError):
        Q.push(cfg, approve=code, client=_client(cfg, fake, True), jira_exists=None, log=lambda *a: None)
    m = json.loads((tmp_path / "out" / "qmetry-map.json").read_text(encoding="utf-8"))
    assert list(m["cases"]) == ["KAN-8-TC01"]


# ------------------------------------------------------------------ run results -> test cycle

def _rows():
    return [{"test_id": "KAN-8-TC01", "story": "KAN-8", "result": "Pass"},
            {"test_id": "KAN-8-TC02", "story": "KAN-8", "result": "Failed (known defect)", "notes": "Saw X"},
            {"test_id": "KAN-4-TC01", "story": "KAN-4", "result": "Skipped"}]


def test_results_off_by_default(tmp_path, env):
    cfg = _setup(tmp_path)
    fake = FakeQMetry()
    with pytest.raises(Q.NotApproved, match="results.enabled"):
        Q.push_results(cfg, _rows(), approve="x", summary="run", client=_client(cfg, fake, True))
    assert fake.log == []


def test_results_push_to_cycle(tmp_path, env):
    cfg = _setup(tmp_path, results={"enabled": True})
    fake = FakeQMetry()
    _push(cfg, fake)
    rp = Q.plan_results(cfg, _rows(), _client(cfg, fake))
    assert rp["problems"] == [] and [i["result"] for i in rp["items"]] == ["Pass", "Fail", "Not Executed"]
    out = Q.push_results(cfg, _rows(), approve=rp["code"], summary="Aurora UI test run 1",
                         client=_client(cfg, fake, True), log=lambda *a: None)
    assert out["results"] == 3
    cy = next(iter(fake.cycles.values()))
    assert cy["summary"] == "Aurora UI test run 1" and sorted(cy["results"].values()) == [31, 32, 34]


def test_results_need_pushed_cases(tmp_path, env):
    cfg = _setup(tmp_path, results={"enabled": True})
    rp = Q.plan_results(cfg, _rows(), _client(cfg, FakeQMetry()))
    assert rp["items"] == [] and rp["problems"][0]["kind"] == "not pushed"


# ------------------------------------------------------------------ CLI

def test_cli_flags():
    from testcase_gen.run import build_parser
    a = build_parser().parse_args(["qmetry", "push", "--story", "KAN-8", "--story", "KAN-4", "--approve", "abc"])
    assert a.action == "push" and a.story == ["KAN-8", "KAN-4"] and a.approve == "abc"


def test_cli_preview_and_push(tmp_path, env, monkeypatch, capsys):
    from testcase_gen import cli
    from testcase_gen.run import build_parser
    cfg = _setup(tmp_path)
    fake = FakeQMetry()
    monkeypatch.setattr(Q, "client_from_config", lambda c, session=None, allow_writes=False:
                        Q.QMetryClient(BASE, API_KEY, session=fake, allow_writes=allow_writes))
    monkeypatch.setattr(Q, "jira_story_checker", lambda c, session=None: None)
    args = build_parser().parse_args(["qmetry", "push"])
    assert cli.cmd_qmetry(args, cfg) == 0
    out = capsys.readouterr().out
    assert "Nothing pushed" in out and fake.writes() == []
    code = re.search(r"Approval code: (\w+)", out).group(1)
    args = build_parser().parse_args(["qmetry", "push", "--approve", code])
    assert cli.cmd_qmetry(args, cfg) == 0
    assert "3 created" in capsys.readouterr().out and len(fake.cases) == 3
    assert cli.cmd_qmetry(build_parser().parse_args(["qmetry", "push", "--approve", "bad"]), cfg) == 2


def test_generate_with_disk_target_does_not_call_qmetry(tmp_path, monkeypatch):
    from testcase_gen import cli
    monkeypatch.setattr(Q, "preview", lambda *a, **k: pytest.fail("QMetry called with target disk"))
    cli._qmetry_after_generate([], C.load_config())


def test_generate_with_qmetry_target_only_previews(tmp_path, env, monkeypatch, capsys):
    from testcase_gen import cli
    cfg = _setup(tmp_path)
    fake = FakeQMetry()
    monkeypatch.setattr(Q, "client_from_config", lambda c, session=None, allow_writes=False:
                        Q.QMetryClient(BASE, API_KEY, session=fake, allow_writes=allow_writes))
    monkeypatch.setattr(Q, "jira_story_checker", lambda c, session=None: None)

    class R:
        key = "KAN-8"
    cli._qmetry_after_generate([R()], cfg)
    out = capsys.readouterr().out
    assert "QMetry push preview" in out and "--approve" in out and fake.writes() == []


# ------------------------------------------------------------------ the five Aurora stories

@pytest.mark.skipif(not (GOLD_DIR / "AUR-201-testcases.json").exists(), reason="gold test cases not present")
def test_gold_aurora_cases_preview_clean(tmp_path, env):
    out = tmp_path / "out"
    for k in ("AUR-201", "AUR-202", "AUR-203", "AUR-204", "AUR-205"):
        d = json.loads((GOLD_DIR / f"{k}-testcases.json").read_text(encoding="utf-8"))
        _write_story(out, k, d["test_cases"])
    cfg = _cfg(tmp_path)
    fake = FakeQMetry()
    plan = Q.preview(cfg, client=_client(cfg, fake), jira_exists=None)
    assert plan.problems == [] and fake.writes() == []
    assert {i["story"] for i in plan.items} == {"KAN-4", "KAN-5", "KAN-6", "KAN-7", "KAN-8"}
    assert {i["folder"] for i in plan.items} == {"Aurora/Login", "Aurora/Supply Protection"}
