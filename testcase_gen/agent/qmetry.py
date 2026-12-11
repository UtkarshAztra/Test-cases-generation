"""QMetry output: push generated test cases to QMetry (QTM4J Cloud) for one Jira project.

Flow (never pushes on its own):
  1. `preview()` reads QMetry (read-only GETs and searches), maps our cases to QMetry fields,
     checks priorities, statuses, labels, folders and story links, and returns a Plan with an
     approval code.
  2. `push(..., approve=<code>)` re-builds the plan and pushes only when the code matches
     (so the person approved exactly what is pushed), `output.target` is `qmetry` and no
     problem is left. Creates folders/labels only when missing; never creates duplicates:
     a case already pushed (mapping file, or found in its folder by its Test ID) is
     updated or skipped (`qmetry.on_existing`).
  3. `push_results()` (off by default: `qmetry.results.enabled`) puts a test run's results
     into a new QMetry Test Cycle.

Secrets (QMETRY_BASE_URL, QMETRY_API_KEY and, for the story check, JIRA_*) come only from
.env via `config.secret` and are registered with the redactor; no message includes them.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .config import MissingSecret, secret
from .trace import redact

TEST_ID_RE = re.compile(r"Test ID:\s*([A-Z]+-\d+-TC\d+)")
PAGE_SIZE = 100
# Suggested QMetry names when one of ours is missing (first match wins).
PRIORITY_SUGGEST = {"critical": ["Blocker", "Highest", "High"], "high": ["High", "Major"],
                    "medium": ["Medium", "Normal"], "low": ["Low", "Minor", "Lowest"]}
STATUS_SUGGEST = {"new": ["To Do", "Open", "New", "Draft"]}
RESULT_MAP_DEFAULT = {"Pass": "Pass", "Fail": "Fail", "Failed (known defect)": "Fail",
                      "Failed (needs confirmation)": "Fail", "Blocked": "Blocked",
                      "Skipped": "Not Executed", "Not finished": "Not Executed"}


class QMetryError(RuntimeError):
    """QMetry call failed. Messages never contain the API key."""


class NotApproved(RuntimeError):
    pass


# ================================================================== client

class QMetryClient:
    """Thin QTM4J Cloud Open API client. Writes are refused unless `allow_writes=True`."""

    def __init__(self, base_url: str, api_key: str, *, timeout_s: float = 30, session=None,
                 allow_writes: bool = False):
        if session is None:
            import requests
            session = requests.Session()
        self.base = base_url.rstrip("/")
        self.timeout = timeout_s
        self.allow_writes = allow_writes
        self.s = session
        self.s.headers.update({"apiKey": api_key, "Content-Type": "application/json", "Accept": "application/json"})
        self.calls: list[tuple[str, str]] = []

    def _req(self, method: str, path: str, *, params=None, body=None):
        is_read = method == "GET" or (method == "POST" and path.endswith("/search"))
        if not is_read and not self.allow_writes:
            raise QMetryError(f"refused {method} {path}: this client is read-only")
        self.calls.append((method, path))
        try:
            r = self.s.request(method, self.base + path, params=params,
                               data=None if body is None else json.dumps(body), timeout=self.timeout)
        except Exception as e:  # network errors: type only, no URL/headers
            raise QMetryError(f"{method} {path}: could not reach QMetry ({type(e).__name__})") from None
        if r.status_code in (401, 403):
            raise QMetryError(f"{method} {path}: QMetry refused the API key (HTTP {r.status_code}). "
                              "Check QMETRY_API_KEY in .env.")
        if r.status_code >= 400:
            try:
                msg = r.json().get("message") or r.text
            except ValueError:
                msg = r.text
            raise QMetryError(redact(f"{method} {path}: HTTP {r.status_code}: {str(msg)[:300]}"))
        if r.status_code == 204 or not (r.text or "").strip():
            return None
        try:
            return r.json()
        except ValueError:
            return None

    # ---- reference data (read)
    def priorities(self, pid):
        return self._req("GET", f"/projects/{pid}/priorities") or []

    def statuses(self, pid):
        return self._req("GET", f"/projects/{pid}/testcase-statuses") or []

    def labels(self, pid):
        return self._req("GET", f"/projects/{pid}/labels") or []

    def execution_results(self, pid):
        return self._req("GET", f"/projects/{pid}/execution-results") or []

    def folders(self, pid) -> list[dict]:
        d = self._req("GET", f"/projects/{pid}/testcase-folders") or []
        return d.get("data", []) if isinstance(d, dict) else d

    def search_cases(self, pid, flt: dict | None = None) -> list[dict]:
        out, start = [], 0
        while True:
            d = self._req("POST", "/testcases/search",
                          params={"startAt": start, "maxResults": PAGE_SIZE, "fields": "description,labels"},
                          body={"filter": {"projectId": pid, **(flt or {})}}) or {}
            page = d.get("data") or []
            out += page
            start += len(page)
            if not page or start >= int(d.get("total") or 0):
                return out

    def folder_cases(self, pid, folder_id) -> list[dict]:
        """Cases in one folder with the fields a test run needs (read-only search)."""
        out, start = [], 0
        while True:
            d = self._req("POST", "/testcases/search",
                          params={"startAt": start, "maxResults": PAGE_SIZE,
                                  "fields": "key,summary,description,labels,priority,status,version,precondition"},
                          body={"filter": {"projectId": pid, "folderId": folder_id}}) or {}
            page = d.get("data") or []
            out += page
            start += len(page)
            if not page or start >= int(d.get("total") or 0):
                return out

    def test_steps(self, cid, no) -> list[dict]:
        """Steps of one case version, in order (read-only search)."""
        out, start = [], 0
        while True:
            d = self._req("POST", f"/testcases/{cid}/versions/{no}/teststeps/search",
                          params={"startAt": start, "maxResults": PAGE_SIZE}, body={}) or {}
            page = d.get("data") or []
            out += page
            start += len(page)
            if not page or start >= int(d.get("total") or 0):
                return sorted(out, key=lambda s: int(s.get("seqNo") or 0))

    # ---- writes (push only)
    def create_label(self, pid, name):
        return self._req("POST", f"/projects/{pid}/labels", body={"name": name})

    def create_folder(self, pid, name, parent_id):
        return self._req("POST", f"/projects/{pid}/testcase-folders", body={"folderName": name, "parentId": parent_id})

    def create_case(self, body):
        return self._req("POST", "/testcases", body=body)

    def update_case(self, cid, no, body):
        return self._req("PUT", f"/testcases/{cid}/versions/{no}", body=body)

    def replace_steps(self, cid, no, steps):
        self._req("POST", f"/testcases/{cid}/versions/{no}/teststeps/remove", body={"deleteAll": True})
        if steps:
            self._req("POST", f"/testcases/{cid}/versions/{no}/teststeps", body=steps)

    def link_story(self, cid, no, jira_key):
        # QMetry's path really is ".../version/{no}/requirements/link" (singular "version").
        return self._req("POST", f"/testcases/{cid}/version/{no}/requirements/link",
                         body={"filter": {"jql": f"key = {jira_key}"}})

    def create_cycle(self, body):
        return self._req("POST", "/testcycles", body=body)

    def link_cycle_cases(self, cycle_id, cases):
        return self._req("POST", f"/testcycles/{cycle_id}/testcases", body={"testCases": cases})

    def cycle_cases(self, cycle_id) -> list[dict]:
        out, start = [], 0
        while True:
            d = self._req("POST", f"/testcycles/{cycle_id}/testcases/search",
                          params={"startAt": start, "maxResults": PAGE_SIZE}, body={"filter": {}}) or {}
            page = d.get("data") or []
            out += page
            start += len(page)
            if not page or start >= int(d.get("total") or 0):
                return out

    def update_execution(self, cycle_id, exec_id, result_id, comment=None):
        body = {"executionResultId": result_id}
        if comment:
            body["comment"] = comment
        return self._req("PUT", f"/testcycles/{cycle_id}/testcase-executions/{exec_id}", body=body)


def client_from_config(cfg, *, session=None, allow_writes: bool = False) -> QMetryClient:
    try:
        base = secret("QMETRY_BASE_URL", cfg)
        key = secret("QMETRY_API_KEY", cfg)
    except MissingSecret as e:
        raise QMetryError(f"{e}; QMetry output needs QMETRY_BASE_URL and QMETRY_API_KEY") from None
    q = cfg.qmetry
    return QMetryClient(base, key, timeout_s=q.get("timeout_s", 30), session=session, allow_writes=allow_writes)


def jira_story_checker(cfg, session=None):
    """Return key -> bool (exists in Jira), or None when Jira secrets are not set. Read-only."""
    try:
        url, user, tok = (secret(n, cfg) for n in ("JIRA_URL", "JIRA_USER", "JIRA_API_TOKEN"))
    except MissingSecret:
        return None
    if session is None:
        import requests
        session = requests.Session()
    session.auth = (user, tok)
    base = url.rstrip("/")
    timeout = cfg.qmetry.get("timeout_s", 30)

    def exists(key: str) -> bool:
        try:
            r = session.get(f"{base}/rest/api/3/issue/{key}", params={"fields": "summary"}, timeout=timeout)
        except Exception as e:
            raise QMetryError(f"Jira check for {key}: could not reach Jira ({type(e).__name__})") from None
        if r.status_code in (401, 403):
            raise QMetryError(f"Jira check for {key}: Jira refused the credentials (HTTP {r.status_code})")
        return r.status_code == 200
    return exists


# ================================================================== local cases

def load_cases(out_dir, stories: list[str] | None = None, *, store=None) -> list[dict]:
    """Cases from out/<KEY>/<KEY>-testcases.json (or the store's case files), in story then case order."""
    if store is not None and store.kind != "files":
        docs = store.case_files()
    else:
        docs = (json.loads(f.read_text(encoding="utf-8")) for f in sorted(Path(out_dir).glob("*/*-testcases.json")))
    cases = []
    for d in docs:
        if stories and d.get("story") not in stories:
            continue
        for c in d.get("test_cases") or []:
            cases.append({**c, "_story": d.get("story")})
    return cases


def map_path(cfg) -> Path:
    return cfg.out_dir / (cfg.qmetry.get("map_file") or "qmetry-map.json")


def _db_store(cfg):
    from testcase_gen.storage import backend, get_store
    return get_store(cfg) if backend(cfg) != "files" else None


def load_map(cfg) -> dict:
    default = {"project_key": cfg.qmetry.project_key, "project_id": cfg.qmetry.project_id, "cases": {}, "cycles": []}
    db = _db_store(cfg)
    if db is not None:
        return db.load_map(default)
    p = map_path(cfg)
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return default


def save_map(cfg, m: dict) -> Path | None:
    db = _db_store(cfg)
    if db is not None:
        db.save_map(m)
        return None
    p = map_path(cfg)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)
    return p


# ================================================================== mapping

def _name_index(items) -> dict[str, dict]:
    return {str(i.get("name", "")).casefold(): i for i in items or []
            if not i.get("isArchive") and not i.get("archived")}


def _suggest(ours: str, available: dict[str, dict], table: dict) -> str | None:
    for cand in table.get(ours.casefold(), []):
        if cand.casefold() in available:
            return available[cand.casefold()]["name"]
    defaults = [v["name"] for v in available.values() if v.get("isDefault")]
    return defaults[0] if defaults else (next(iter(available.values()))["name"] if available else None)


def folder_for(case: dict, cfg) -> list[str] | None:
    """Folder path for a case, e.g. ["Aurora", "Supply Protection"], from its page label (first label)."""
    q = cfg.qmetry
    folders = q.get("folders").to_dict() if q.get("folders") else {}
    page = (case.get("labels") or [None])[0]
    name = folders.get(page)
    if not name:
        return None
    root = q.get("folder_root")
    return [root, name] if root else [name]


def story_key_for(case: dict, cfg) -> str:
    from .jira_source import story_key_map
    rid = case.get("requirement_id") or case.get("_story") or ""
    return story_key_map(cfg).get(rid, rid)


def estimated_hms(minutes) -> str | None:
    """Minutes -> QMetry estimatedTime "HH:MM:SS" (6 -> "00:06:00", 75 -> "01:15:00"); None when empty or not
    positive. QTM4J create and update both refuse anything else ("Expected HH:MM:SS")."""
    if minutes is None or isinstance(minutes, bool) or str(minutes).strip() == "":
        return None
    try:
        total = int(round(float(minutes)))
    except (TypeError, ValueError):
        return None
    if total <= 0:
        return None
    return f"{total // 60:02d}:{total % 60:02d}:00"


def fields_for(case: dict, cfg) -> dict:
    """Our case -> QMetry fields, by name (ids are resolved at push time)."""
    q = cfg.qmetry
    pmap = q.get("priority_map").to_dict() if q.get("priority_map") else {}
    smap = q.get("status_map").to_dict() if q.get("status_map") else {}
    parts = case.get("description_parts") or {}
    f = {
        "summary": case["summary"],
        "description": case.get("description") or "",
        "precondition": parts.get("preconditions") or "",
        "priority": pmap.get(case["priority"], case["priority"]),
        "status": smap.get(case["status"], case["status"]),
        "labels": list(case.get("labels") or []),
        "steps": [{"stepDetails": s["step_description"], "testData": s.get("input_data") or "",
                   "expectedResult": s.get("expected_outcome") or ""} for s in case["steps"]],
    }
    est = estimated_hms(case.get("estimated_minutes"))
    if est:                 # only when set, so cases without it keep their content hash
        f["estimatedTime"] = est
    return f


def content_hash(fields: dict, folder: list[str] | None, story: str) -> str:
    blob = json.dumps({"f": fields, "folder": folder, "story": story}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def _find_folder(tree: list[dict], path: list[str]):
    """Return (folder id or None, number of path parts that already exist)."""
    level, fid = tree, None
    for i, name in enumerate(path):
        hit = next((f for f in level or [] if str(f.get("name", "")).casefold() == name.casefold()), None)
        if hit is None:
            return None, i
        fid, level = hit.get("id"), hit.get("children") or []
    return fid, len(path)


# ================================================================== plan

@dataclass
class Plan:
    project_key: str
    project_id: int
    items: list[dict] = field(default_factory=list)       # one per case
    problems: list[dict] = field(default_factory=list)    # block the push
    notes: list[str] = field(default_factory=list)        # will happen on push, not blocking
    folders_to_create: list[str] = field(default_factory=list)
    labels_to_create: list[str] = field(default_factory=list)
    ref: dict = field(default_factory=dict)               # QMetry reference data (name -> id)

    @property
    def code(self) -> str:
        core = {"p": self.project_id,
                "i": [(i["case_id"], i["action"], i["hash"], i["folder"], i["story"]) for i in self.items],
                "x": sorted(json.dumps(p, sort_keys=True) for p in self.problems),
                "f": self.folders_to_create, "l": self.labels_to_create}
        return hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()[:10]

    def counts(self) -> dict:
        c = {"create": 0, "update": 0, "skip": 0}
        for i in self.items:
            c[i["action"]] += 1
        return c

    def render(self) -> str:
        c = self.counts()
        by_folder: dict[str, int] = {}
        for i in self.items:
            by_folder[i["folder"] or "(no folder)"] = by_folder.get(i["folder"] or "(no folder)", 0) + 1
        stories = sorted({i["story"] for i in self.items})
        L = [f"QMetry push preview: project {self.project_key} (id {self.project_id})",
             f"  Cases: {len(self.items)}  (new {c['create']}, update {c['update']}, unchanged/skip {c['skip']})",
             f"  Stories linked: {', '.join(stories) or '-'}",
             "  Folders:"] + [f"    {f}: {n} case(s)" + ("  [will be created]" if f in self.folders_to_create else "")
                              for f, n in sorted(by_folder.items())]
        if self.labels_to_create:
            L.append(f"  Labels to create in QMetry: {', '.join(self.labels_to_create)}")
        L += [f"  Note: {n}" for n in self.notes]
        if self.problems:
            L.append(f"  PROBLEMS ({len(self.problems)}) - push is blocked until fixed:")
            for p in self.problems:
                cases = p.get("cases") or []
                more = f" ({len(cases)} case(s): {', '.join(cases[:4])}{', ...' if len(cases) > 4 else ''})" if cases else ""
                L.append(f"    - {p['kind']}: {p['detail']}{more}")
                L.append(f"      suggested fix: {p['fix']}")
        else:
            L.append("  Problems: none")
        L.append(f"  Approval code: {self.code}")
        return "\n".join(L)


def _add_problem(problems: list[dict], kind: str, detail: str, fix: str, case_id: str | None):
    for p in problems:
        if p["kind"] == kind and p["detail"] == detail:
            if case_id:
                p["cases"].append(case_id)
            return
    problems.append({"kind": kind, "detail": detail, "fix": fix, "cases": [case_id] if case_id else []})


def build_plan(cases: list[dict], cfg, client: QMetryClient, *, jira_exists=None, mapping: dict | None = None) -> Plan:
    """Read-only: compare our cases with QMetry and decide create / update / skip per case."""
    q = cfg.qmetry
    pid = q.project_id
    plan = Plan(project_key=q.project_key, project_id=pid)
    mapping = mapping if mapping is not None else load_map(cfg)
    known = mapping.get("cases") or {}
    on_existing = q.get("on_existing", "update")
    if on_existing not in ("update", "skip"):
        raise ValueError(f"qmetry.on_existing must be update or skip, not {on_existing!r}")

    prios = _name_index(client.priorities(pid))
    stats = _name_index(client.statuses(pid))
    labels = {str(x.get("name", "")).casefold(): x for x in client.labels(pid)}
    tree = client.folders(pid)
    plan.ref = {"priority": {k: v["id"] for k, v in prios.items()}, "status": {k: v["id"] for k, v in stats.items()},
                "label": {k: v["id"] for k, v in labels.items()}}

    # existing QMetry cases per folder, indexed by our Test ID (guards against duplicates
    # when the mapping file is missing)
    found_by_tid: dict[str, dict] = {}
    searched: set[str] = set()
    jira_seen: dict[str, bool] = {}
    missing_labels: set[str] = set()

    for c in cases:
        cid = c["id"]
        f = fields_for(c, cfg)
        folder = folder_for(c, cfg)
        story = story_key_for(c, cfg)
        fpath = "/".join(folder) if folder else None

        if folder is None:
            page = (c.get("labels") or ["?"])[0]
            _add_problem(plan.problems, "folder", f"no QMetry folder for page label '{page}'",
                         f"add it to qmetry.folders in agent.yaml, e.g. {page}: <Folder name>", cid)
        else:
            fid, depth = _find_folder(tree, folder)
            if fid is None:
                for i in range(depth, len(folder)):
                    p = "/".join(folder[: i + 1])
                    if p not in plan.folders_to_create:
                        plan.folders_to_create.append(p)
            elif fpath not in searched:
                searched.add(fpath)
                for qc in client.search_cases(pid, {"folderId": fid}):
                    m = TEST_ID_RE.search(qc.get("description") or "")
                    if m:
                        found_by_tid.setdefault(m.group(1), qc)

        if f["priority"].casefold() not in prios:
            sug = _suggest(f["priority"], prios, PRIORITY_SUGGEST)
            _add_problem(plan.problems, "priority", f"'{f['priority']}' is not a QMetry priority in {q.project_key} "
                         f"(QMetry has: {', '.join(v['name'] for v in prios.values())})",
                         f"map it in agent.yaml: qmetry.priority_map: {{{c['priority']}: {sug}}}", cid)
        if f["status"].casefold() not in stats:
            sug = _suggest(f["status"], stats, STATUS_SUGGEST)
            _add_problem(plan.problems, "status", f"'{f['status']}' is not a QMetry test case status in {q.project_key} "
                         f"(QMetry has: {', '.join(v['name'] for v in stats.values())})",
                         f"map it in agent.yaml: qmetry.status_map: {{{c['status']}: {sug}}}", cid)
        for lab in f["labels"]:
            if lab.casefold() not in labels:
                missing_labels.add(lab)

        if q.get("link_requirements", True):
            if not re.fullmatch(rf"{re.escape(q.project_key)}-\d+", story or ""):
                _add_problem(plan.problems, "story link", f"requirement '{story}' is not a {q.project_key} Jira key",
                             f"add it to qmetry.story_map in agent.yaml, e.g. {story}: {q.project_key}-<n>", cid)
            elif jira_exists is not None:
                if story not in jira_seen:
                    jira_seen[story] = bool(jira_exists(story))
                if not jira_seen[story]:
                    _add_problem(plan.problems, "story link", f"Jira story {story} was not found",
                                 "check the story key / qmetry.story_map", cid)

        h = content_hash(f, folder, story)
        prev = known.get(cid)
        existing = None
        if prev:
            existing = {"id": prev["id"], "key": prev.get("key"), "versionNo": prev.get("versionNo", 1),
                        "labels": prev.get("labels", []), "linked": prev.get("linked", False), "hash": prev.get("hash")}
        elif cid in found_by_tid:
            qc = found_by_tid[cid]
            existing = {"id": qc["id"], "key": qc.get("key"),
                        "versionNo": (qc.get("version") or {}).get("versionNo") or qc.get("versionNo") or 1,
                        "labels": None, "linked": False, "hash": None}
        if existing is None:
            action = "create"
        elif existing["hash"] == h or on_existing == "skip":
            action = "skip"
        else:
            action = "update"
        plan.items.append({"case_id": cid, "story": story, "folder": fpath, "action": action, "hash": h,
                           "fields": f, "existing": existing})

    if jira_exists is None and q.get("link_requirements", True):
        plan.notes.append("Jira story keys were not checked (JIRA_* not set in .env).")
    if missing_labels:
        names = sorted(missing_labels)
        if q.get("create_missing_labels", False):
            plan.labels_to_create = names
        else:
            _add_problem(plan.problems, "labels", f"{len(names)} label(s) do not exist in QMetry {q.project_key}: "
                         f"{', '.join(names)}",
                         "let the agent create them on push (qmetry.create_missing_labels: true), "
                         "or create them in QMetry > Configuration > Labels", None)
    plan.notes.append("On update, the QMetry status is not changed (people move it after review); "
                      "steps are replaced with the generated ones.")
    return plan


def preview(cfg, *, stories: list[str] | None = None, client=None, jira_exists="auto") -> Plan:
    cases = load_cases(cfg.out_dir, stories, store=_db_store(cfg))
    if not cases:
        raise QMetryError(f"no generated test cases under {cfg.out_dir}"
                          + (f" for {', '.join(stories)}" if stories else ""))
    client = client or client_from_config(cfg)
    if jira_exists == "auto":
        jira_exists = jira_story_checker(cfg) if cfg.qmetry.get("link_requirements", True) else None
    return build_plan(cases, cfg, client, jira_exists=jira_exists)


# ================================================================== push

def target(cfg) -> str:
    t = (cfg.to_dict().get("output") or {}).get("target", "disk")
    if t not in ("disk", "qmetry"):
        raise ValueError(f"output.target must be disk or qmetry, not {t!r}")
    return t


def _ensure_folder(client, pid, path: list[str], cache: dict) -> int:
    key = "/".join(path)
    if key in cache:
        return cache[key]
    tree = client.folders(pid)
    fid, depth = _find_folder(tree, path)
    if fid is not None:
        cache[key] = fid
        return fid
    parent = -1
    if depth:
        parent, _ = _find_folder(tree, path[:depth])
    for name in path[depth:]:
        made = client.create_folder(pid, name, parent) or {}
        parent = made.get("id")
        if parent is None:
            raise QMetryError(f"QMetry did not return an id for new folder {name!r}")
    cache[key] = parent
    return parent


def push(cfg, *, approve: str, stories: list[str] | None = None, client=None, jira_exists="auto",
         log=print) -> dict:
    """Push the previewed plan. Requires output.target: qmetry and the preview's approval code."""
    if target(cfg) != "qmetry":
        raise NotApproved("output.target is 'disk'. Set output.target: qmetry in agent.yaml to allow pushing.")
    client = client or client_from_config(cfg, allow_writes=True)
    plan = preview(cfg, stories=stories, client=client, jira_exists=jira_exists)
    if approve != plan.code:
        raise NotApproved(f"approval code {approve!r} does not match the current preview ({plan.code}). "
                          "QMetry or the cases changed: review the new preview and approve again.")
    if plan.problems:
        raise NotApproved(f"{len(plan.problems)} problem(s) left; fix them first (see preview).")

    q, pid = cfg.qmetry, plan.project_id
    mapping = load_map(cfg)
    mapping.update({"project_key": q.project_key, "project_id": pid})
    for name in plan.labels_to_create:
        made = client.create_label(pid, name) or {}
        plan.ref["label"][name.casefold()] = made.get("id")
        log(f"  created label {name}")
    folder_cache: dict = {}
    done = {"created": 0, "updated": 0, "skipped": 0}
    for it in plan.items:
        cid, f = it["case_id"], it["fields"]
        if it["action"] == "skip":
            done["skipped"] += 1
            continue
        folder_id = _ensure_folder(client, pid, it["folder"].split("/"), folder_cache)
        label_ids = [plan.ref["label"][l.casefold()] for l in f["labels"]]
        prio = plan.ref["priority"][f["priority"].casefold()]
        if it["action"] == "create":
            made = client.create_case({
                "projectId": pid, "folderId": folder_id, "summary": f["summary"], "description": f["description"],
                "precondition": f["precondition"], "priority": prio,
                "status": plan.ref["status"][f["status"].casefold()], "labels": label_ids, "steps": f["steps"],
                **({"estimatedTime": f["estimatedTime"]} if f.get("estimatedTime") else {})}) or {}
            if not made.get("id"):
                raise QMetryError(f"{cid}: QMetry did not return an id for the new test case")
            rec = {"id": made["id"], "key": made.get("key"), "versionNo": made.get("versionNo") or 1, "linked": False}
            done["created"] += 1
        else:
            ex = it["existing"]
            old = ex["labels"] if ex["labels"] is not None else []
            body = {"summary": f["summary"], "description": f["description"], "precondition": f["precondition"],
                    "priority": prio}
            add = [plan.ref["label"][l.casefold()] for l in f["labels"] if l not in old]
            delete = [plan.ref["label"][l.casefold()] for l in old
                      if l not in f["labels"] and l.casefold() in plan.ref["label"]]
            if add or delete:           # QMetry refuses a labels object with both lists empty
                body["labels"] = {"add": add, "delete": delete}
            if f.get("estimatedTime"):  # HH:MM:SS, same as create
                body["estimatedTime"] = f["estimatedTime"]
            client.update_case(ex["id"], ex["versionNo"], body)
            client.replace_steps(ex["id"], ex["versionNo"], f["steps"])
            rec = {"id": ex["id"], "key": ex.get("key"), "versionNo": ex["versionNo"], "linked": ex.get("linked", False)}
            done["updated"] += 1
        if q.get("link_requirements", True) and not rec["linked"]:
            client.link_story(rec["id"], rec["versionNo"], it["story"])
            rec["linked"] = True
        rec.update({"story": it["story"], "folder": it["folder"], "labels": f["labels"], "hash": it["hash"],
                    "pushed_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        mapping.setdefault("cases", {})[cid] = rec
        save_map(cfg, mapping)          # after every case, so a failure part-way keeps what was pushed
        log(f"  {it['action']}d {cid} -> {rec.get('key') or rec['id']}")
    save_map(cfg, mapping)
    return {**done, "map_file": str(map_path(cfg))}


# ================================================================== test run results -> Test Cycle

def plan_results(cfg, rows: list[dict], client) -> dict:
    """Read-only: map run rows (run_result schema) to QMetry execution results."""
    q = cfg.qmetry
    rq = q.get("results")
    rmap = {**RESULT_MAP_DEFAULT, **(rq.get("result_map").to_dict() if rq and rq.get("result_map") else {})}
    avail = _name_index(client.execution_results(q.project_id))
    known = load_map(cfg).get("cases") or {}
    items, problems = [], []
    for r in rows:
        tid, res = r["test_id"], rmap.get(r["result"], r["result"])
        if tid not in known:
            _add_problem(problems, "not pushed", "case is not in QMetry yet", "push the test cases first", tid)
            continue
        if res.casefold() not in avail:
            _add_problem(problems, "result", f"'{res}' is not a QMetry execution result "
                         f"(QMetry has: {', '.join(v['name'] for v in avail.values())})",
                         f"map it in qmetry.results.result_map: {{{r['result']}: <QMetry name>}}", tid)
            continue
        items.append({"test_id": tid, "qmetry": known[tid], "result": res,
                      "result_id": avail[res.casefold()]["id"], "notes": r.get("notes") or ""})
    code = hashlib.sha256(json.dumps([(i["test_id"], i["result"]) for i in items] + problems,
                                     sort_keys=True).encode()).hexdigest()[:10]
    return {"items": items, "problems": problems, "code": code}


def push_results(cfg, rows: list[dict], *, approve: str, summary: str, client=None, log=print) -> dict:
    """Create a Test Cycle, link the run's cases and set each execution result. Off unless qmetry.results.enabled."""
    rq = cfg.qmetry.get("results")
    if not (rq and rq.get("enabled", False)):
        raise NotApproved("pushing run results is off (qmetry.results.enabled: false).")
    if target(cfg) != "qmetry":
        raise NotApproved("output.target is 'disk'. Set output.target: qmetry in agent.yaml to allow pushing.")
    client = client or client_from_config(cfg, allow_writes=True)
    rp = plan_results(cfg, rows, client)
    if approve != rp["code"]:
        raise NotApproved(f"approval code {approve!r} does not match the current results preview ({rp['code']}).")
    if rp["problems"]:
        raise NotApproved(f"{len(rp['problems'])} problem(s) left; fix them first.")
    pid = cfg.qmetry.project_id
    cyc = client.create_cycle({"projectId": pid, "summary": summary}) or {}
    if not cyc.get("id"):
        raise QMetryError("QMetry did not return an id for the new test cycle")
    client.link_cycle_cases(cyc["id"], [{"id": i["qmetry"]["id"], "versionNo": i["qmetry"].get("versionNo", 1)}
                                        for i in rp["items"]])
    exec_by_case = {c.get("id"): c.get("testCaseExecutionId") for c in client.cycle_cases(cyc["id"])}
    n = 0
    for i in rp["items"]:
        ex = exec_by_case.get(i["qmetry"]["id"])
        if ex is None:
            log(f"  {i['test_id']}: not found in the cycle, result not set")
            continue
        client.update_execution(cyc["id"], ex, i["result_id"], redact(i["notes"])[:1000] or None)
        n += 1
    mapping = load_map(cfg)
    mapping.setdefault("cycles", []).append({"id": cyc["id"], "key": cyc.get("key"), "summary": summary,
                                             "results": n, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    save_map(cfg, mapping)
    log(f"  test cycle {cyc.get('key') or cyc['id']}: {n} result(s) set")
    return {"cycle": cyc.get("key") or cyc["id"], "results": n}
