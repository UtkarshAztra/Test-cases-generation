"""FastAPI app for the TestCase-Gen UI (local only). Every route wraps existing agent code.

Security: binds to localhost (see cli.cmd_ui); mutating requests need the header `X-TCG-UI: 1` and no
CORS is enabled, so other sites can't call it; no secret is ever returned; Jira is read-only; QMetry is
written only by an approved commit with the push switches on.
"""
from __future__ import annotations

import logging
from pathlib import Path

from fastapi import Body, FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from testcase_gen.agent import check_rules
from testcase_gen.agent import config as C
from testcase_gen.agent import rules
from testcase_gen.agent.knowledge import Knowledge
from testcase_gen.agent.trace import redact

from . import cases as K
from . import dashboard as D
from . import push as P
from . import review_summary as RS
from . import status as T
from . import store as S
from . import stories as ST
from . import types_summary as TS
from .errors import ApiError
from .jobs import JobRegistry

STATIC = Path(__file__).parent / "static"
FILES = {"json": "{k}-testcases.json", "review": "{k}-review.md", "xlsx": "{k}-testcases.xlsx"}
MUTATING = {"POST", "PUT", "PATCH", "DELETE"}
LOG = logging.getLogger(__name__)


def _has_secret(cfg, name: str) -> bool:
    try:
        C.secret(name, cfg)
        return True
    except C.MissingSecret:
        return False


def create_app(cfg, *, jira_client=None, qmetry_client=None, adapter_factory=None, jira_exists="auto") -> FastAPI:
    C.register_all_secrets(cfg)
    app = FastAPI(title="TestCase-Gen UI", docs_url=None, redoc_url=None, openapi_url=None)
    jobs = JobRegistry(cfg, adapter_factory=adapter_factory, qmetry_client=qmetry_client, jira_exists=jira_exists)
    app.state.cfg, app.state.jobs = cfg, jobs

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if request.method in MUTATING and request.headers.get("x-tcg-ui") != "1":
            return JSONResponse(ApiError("FORBIDDEN", "Missing X-TCG-UI header.", 403).body(), status_code=403)
        return await call_next(request)

    @app.exception_handler(ApiError)
    async def api_error(_: Request, e: ApiError):
        return JSONResponse(e.body(), status_code=e.http)

    @app.exception_handler(Exception)
    async def internal(_: Request, e: Exception):
        err = ApiError("INTERNAL", f"{type(e).__name__}: {redact(str(e))[:300]}", 500)
        return JSONResponse(err.body(), status_code=500)

    # ---------------------------------------------------------------- helpers
    def row_for(key: str) -> dict:
        return ST.find(cfg, key, jira_client)

    def with_status(row: dict) -> dict:
        ik = row["internal_key"]
        active = jobs.active_for(ik)
        st = T.story_status(cfg, row, jobs.view(active) if active else None, jobs.last_for(ik))
        page = ((row.get("story") or {}).get("page_labels") or [None])[0]
        return {k: row[k] for k in ("key", "internal_key", "summary", "jira_status", "jira_type", "jira_updated")} | \
            {"page_label": page, "job_id": active["job_id"] if active else None, **st}

    def jira_url(key: str) -> str | None:
        try:
            return C.secret("JIRA_URL", cfg).rstrip("/") + "/browse/" + key
        except C.MissingSecret:
            return None

    def removed_committed(row, cases) -> list[dict]:
        from testcase_gen.agent import qmetry as Q
        ids = {c["id"] for c in cases}
        return [{"case_id": cid, "qmetry_key": r.get("key")} for cid, r in sorted((Q.load_map(cfg).get("cases") or {}).items())
                if cid.startswith(row["internal_key"] + "-TC") and cid not in ids]

    def review_view(ik: str, data: dict) -> dict:
        """Review details (spec Phase1/improvements/review-details/02): code rules re-run now, no LLM."""
        try:
            steps = S.load_steps(cfg, ik)
            plan = {"ui_types": data["ui_type_plan"]} if data.get("ui_type_plan") else None
            live = [i._asdict() for i in check_rules.check(data.get("test_cases") or [],
                                                            data.get("acceptance_criteria") or {}, plan,
                                                            rules.load_settings(), ui_map=steps.get("2-ui-map"))
                    if i.kind != "qmetry"]
            return RS.summarise(data, live_issues=live, baseline_cases=S.agent_baseline(cfg, ik, data), steps=steps)
        except Exception:  # noqa: BLE001 - never break the story view for the review panel
            LOG.exception("review summary failed for %s", ik)
            return {"available": False, "error": True}

    def testcases_view(row) -> dict | None:
        ik = row["internal_key"]
        data = S.load_testcases(cfg, ik)
        if not data:
            return None
        cs = data.get("test_cases") or []
        states = P.case_states(cfg, ik, cs)
        return {"version": data["ui"]["version"], "generated": data.get("generated"),
                "saved_at": data["ui"].get("saved_at"), "source": data["ui"].get("source"), "model": data.get("model"),
                "acceptance_criteria": data.get("acceptance_criteria") or {},
                "warnings": data.get("warnings") or [], "open_flags": data.get("open_flags") or [],
                "test_cases": [{**c, "commit": states.get(c["id"])} for c in cs],
                "type_summary": TS.summarise(data),
                "review_summary": review_view(ik, data),
                "removed_committed": removed_committed(row, cs)}

    def open_questions(ik: str, key: str) -> list[dict]:
        return [q for q in Knowledge(cfg.knowledge_dir).questions()
                if q.get("status") == "open" and q.get("story") in (ik, key)]

    def dashboard_rows() -> tuple[list[dict], bool, str | None]:
        """Story rows from the cached list only (never Jira); else the story folders with saved cases."""
        cached = ST.cached_stories(cfg)
        if cached and cached.get("stories") is not None:
            return cached["stories"], True, None
        rows = []
        out = Path(cfg.out_dir)
        for d in sorted(out.iterdir()) if out.is_dir() else []:
            if d.is_dir() and S.KEY_RE.match(d.name) and (d / f"{d.name}-testcases.json").is_file():
                rows.append({"key": ST.jira_key(cfg, d.name), "internal_key": d.name, "summary": "", "jira_status": "",
                             "jira_type": "", "jira_updated": None, "story": None, "input_stop": None, "warnings": []})
        return rows, False, "Story list not loaded from Jira yet; showing stories with saved cases."

    def not_busy(ik):
        if jobs.active_for(ik):
            raise ApiError("JOB_RUNNING", "Something is already running for this story.", 409)

    # ---------------------------------------------------------------- page
    @app.get("/", response_class=HTMLResponse)
    def index():
        page = STATIC / "index.html"
        if not page.exists():
            return HTMLResponse("<!doctype html><title>TestCase-Gen</title><p>UI not built yet.</p>")
        return FileResponse(page, headers={"Cache-Control": "no-store"})

    # ---------------------------------------------------------------- meta
    @app.get("/api/health")
    def health(check: int = 0):
        out = {"jira_configured": all(_has_secret(cfg, n) for n in ("JIRA_URL", "JIRA_USER", "JIRA_API_TOKEN")),
               "qmetry_configured": all(_has_secret(cfg, n) for n in ("QMETRY_BASE_URL", "QMETRY_API_KEY")),
               "llm_profile_set": bool(cfg.llm.get("databricks_profile")) or cfg.llm.provider != "databricks",
               "push_enabled": P.push_enabled(cfg)}
        if check:
            try:
                ST.stories(cfg, jira_client, refresh=True)
                out["jira_ok"] = True
            except ApiError:
                out["jira_ok"] = False
        return out

    @app.get("/api/meta")
    def meta():
        s = rules.load_settings()
        ui = cfg.to_dict().get("ui") or {}
        return {"priorities": s["priorities"], "labels": sorted(rules.all_labels(s)), "modules": s["modules"],
                "categories": s["categories"], "push_enabled": P.push_enabled(cfg), "poll_ms": ui.get("poll_ms", 1000),
                "jira_project": (cfg.to_dict().get("jira") or {}).get("project_key"),
                "qmetry_project": (cfg.to_dict().get("qmetry") or {}).get("project_key")}

    # ---------------------------------------------------------------- stories
    @app.get("/api/stories")
    def list_stories():
        d = ST.stories(cfg, jira_client)
        return {"fetched_at": d.get("fetched_at"), "from_cache": d.get("from_cache", False),
                "refresh_error": d.get("refresh_error"), "stories": [with_status(r) for r in d["stories"]]}

    @app.post("/api/stories/refresh")
    def refresh():
        d = ST.stories(cfg, jira_client, refresh=True)
        return {"fetched_at": d.get("fetched_at"), "from_cache": d.get("from_cache", False),
                "refresh_error": d.get("refresh_error"), "stories": [with_status(r) for r in d["stories"]]}

    @app.get("/api/stories/{key}")
    def story(key: str):
        row = row_for(key)
        ik, story_in = row["internal_key"], row.get("story") or {}
        qs = open_questions(ik, row["key"])
        active = jobs.active_for(ik)
        return {**with_status(row),
                "jira": {"type": row.get("jira_type"), "status": row.get("jira_status"),
                         "updated": row.get("jira_updated"), "url": jira_url(row["key"])},
                "story": {"as_a": (story_in.get("story") or {}).get("as_a"),
                          "i_want": (story_in.get("story") or {}).get("i_want"),
                          "so_that": (story_in.get("story") or {}).get("so_that"),
                          "acceptance_criteria": story_in.get("acceptance_criteria") or [],
                          "open_questions": story_in.get("open_questions") or [],
                          "page_label": ((story_in.get("page_labels") or [None])[0])} if story_in else None,
                "input_stop": row.get("input_stop"), "warnings": row.get("warnings") or [],
                "questions": [{"id": q["id"], "text": q.get("text"), "source": q.get("source")} for q in qs],
                "testcases": testcases_view(row),
                "job": jobs.view(active) if active else None, "last_job": jobs.last_for(ik)}

    # ---------------------------------------------------------------- dashboard (read-only, saved files only)
    @app.get("/api/dashboard")
    def dashboard():
        rows, from_cache, note = dashboard_rows()
        out_rows, runs = [], []
        for row in rows:
            ik = row.get("internal_key") or row.get("key")
            try:
                st = with_status(row)
                data = S.load_testcases(cfg, ik)
                extra = {}
                if data:
                    cs = data.get("test_cases") or []
                    base = S.agent_baseline(cfg, ik, data)
                    written = S.load_step(cfg, ik, "4-cases-written")
                    extra = {"case_states": P.case_states(cfg, ik, cs), "type_summary": TS.summarise(data),
                             "review_summary": review_view(ik, data),
                             "baseline_count": len(base) if base is not None else None,
                             "written_count": len(written) if isinstance(written, list) else None}
                r = D.story_row(st, data, questions_open=len(open_questions(ik, row["key"])),
                                runs=S.trace_runs(cfg, ik), **extra)
            except Exception:  # noqa: BLE001 - one bad story never breaks the dashboard
                LOG.exception("dashboard row failed for %s", ik)
                r = D.story_row({k: row.get(k) for k in ("key", "internal_key", "summary")}, None)
                r["row"]["error"] = D.STORY_ERROR
            out_rows.append(r["row"])
            runs += r["runs"]
        q = cfg.to_dict().get("qmetry") or {}
        ov = D.overall(out_rows, priorities=rules.load_settings()["priorities"],
                       priority_map=dict(q.get("priority_map") or {}), flagged_types=rules.FLAGGED_UI_TYPES,
                       short=TS.SHORT, usability_note=TS.USABILITY_NOTE)
        runs.sort(key=lambda x: x.get("started_at") or "", reverse=True)
        return {"generated_at": S.now(), "from_cache": from_cache, "note": note, "overall": ov,
                "stories": [D.public(r) for r in out_rows], "runs": runs}

    # ---------------------------------------------------------------- generate / jobs
    @app.post("/api/stories/{key}/generate", status_code=202)
    def generate(key: str, body: dict = Body(default={})):
        row = row_for(key)
        ik = row["internal_key"]
        mode = body.get("mode", "new")
        if mode not in ("new", "regenerate"):
            raise ApiError("BAD_REQUEST", "mode must be new or regenerate.", 400)
        if mode == "new" and S.load_testcases(cfg, ik):
            raise ApiError("HAS_EDITS", "This story already has test cases. Regenerate replaces the draft.", 409)
        j = jobs.start_generate(row["key"], ik, assumptions_only=bool(body.get("assumptions_only")))
        return {"job_id": j["job_id"]}

    @app.get("/api/jobs/{job_id}")
    def job(job_id: str):
        return jobs.get(job_id)

    @app.post("/api/jobs/{job_id}/cancel", status_code=202)
    def cancel(job_id: str):
        return jobs.cancel(job_id)

    # ---------------------------------------------------------------- save
    @app.put("/api/stories/{key}/cases")
    def save(key: str, body: dict = Body(...)):
        row = row_for(key)
        ik = row["internal_key"]
        not_busy(ik)
        data = S.load_testcases(cfg, ik)
        if not data:
            raise ApiError("NO_CASES", "This story has no test cases yet.", 404)
        if body.get("base_version") != data["ui"]["version"]:
            raise ApiError("VERSION_CONFLICT", "This story changed since you opened it. Reload and apply your "
                           "changes again.", 409)
        settings = rules.load_settings()
        incoming = body.get("test_cases")
        if not isinstance(incoming, list):
            raise ApiError("BAD_REQUEST", "test_cases must be a list.", 400)
        merged, _gone = K.merge(ik, data["test_cases"], incoming, body.get("deleted") or [],
                                story=row.get("story"), settings=settings, kn_root=cfg.knowledge_dir)
        pr = K.problems(merged, settings)
        if pr:
            raise ApiError("INVALID_CASES", f"{len(pr)} problem(s) to fix before saving.", 422, fields=pr)
        new = {k: v for k, v in data.items() if k != "ui"}
        new["test_cases"] = merged
        version = S.save_testcases(cfg, ik, new, "edit")
        plan = {"ui_types": data["ui_type_plan"]} if data.get("ui_type_plan") else None
        tv = testcases_view(row)
        return {"version": version, "problems": [],
                "notes": K.notes(merged, data.get("acceptance_criteria") or {}, plan, settings),
                "test_cases": tv["test_cases"], "removed_committed": tv["removed_committed"]}

    # ---------------------------------------------------------------- QMetry
    @app.post("/api/stories/{key}/commit/preview")
    def preview(key: str, body: dict = Body(default={})):
        row = row_for(key)
        ik = row["internal_key"]
        not_busy(ik)
        data = S.load_testcases(cfg, ik)
        if not data:
            raise ApiError("NO_CASES", "This story has no test cases yet.", 404)
        if body.get("version") != data["ui"]["version"]:
            raise ApiError("VERSION_CONFLICT", "Save your changes first, or reload.", 409)
        return P.preview_story(cfg, ik, client=qmetry_client, jira_exists=jira_exists)

    @app.post("/api/stories/{key}/commit")
    def commit(key: str, body: dict = Body(default={})):
        row = row_for(key)
        ik = row["internal_key"]
        if body.get("approve") is not True:
            raise ApiError("APPROVAL_REQUIRED", "Approval is required to commit.", 400)
        not_busy(ik)
        code = body.get("code") or ""
        if not P.push_enabled(cfg):
            return JSONResponse(P.commit_story(cfg, ik, code, True, client=qmetry_client, jira_exists=jira_exists))
        pv = P.preview_story(cfg, ik, client=qmetry_client, jira_exists=jira_exists)
        if pv["code"] != code:
            raise ApiError("PREVIEW_INVALID", "QMetry or the cases changed after the preview. Preview again.", 409)
        if pv["blocking"]:
            raise ApiError("PREVIEW_BLOCKED", "The preview has problems to fix first.", 409)
        j = jobs.start_commit(row["key"], ik, code, pv)
        return JSONResponse({"commit_id": j["job_id"]}, status_code=202)

    @app.get("/api/commits/{commit_id}")
    def commit_job(commit_id: str):
        return jobs.get(commit_id)

    # ---------------------------------------------------------------- files
    @app.get("/api/stories/{key}/files/{name}")
    def files(key: str, name: str):
        row = row_for(key)
        ik = row["internal_key"]
        if name not in FILES:
            raise ApiError("FILE_NOT_FOUND", "File not found.", 404)
        p = S.story_dir(cfg, ik) / FILES[name].format(k=ik)
        if not p.is_file():
            raise ApiError("FILE_NOT_FOUND", "File not found.", 404)
        return FileResponse(p, filename=p.name)

    app.router.on_shutdown.append(jobs.shutdown)
    return app
