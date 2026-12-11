"""QMetry preview / approved commit for one story, on top of agent/qmetry (no second QMetry client).

The preview's approval code is main's `Plan.code`. Approving calls `qmetry.push(approve=code)`, which
rebuilds the plan and refuses if QMetry or the cases changed since the preview. On top of that the UI
requires `approve: true` and its own kill switch `ui.push_enabled` (default false).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from testcase_gen.agent import qmetry as Q
from testcase_gen.agent.trace import redact

from .errors import ApiError

AUDIT_FIELDS = ("ts", "code", "action", "result", "counts", "message")


def push_enabled(cfg) -> bool:
    ui = cfg.to_dict().get("ui") or {}
    return bool(ui.get("push_enabled")) and Q.target(cfg) == "qmetry"


def audit(cfg, internal_key: str, **fields) -> None:
    rec = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    rec.update({k: v for k, v in fields.items() if k in AUDIT_FIELDS})
    from testcase_gen.storage import backend, get_store
    if backend(cfg) != "files":
        get_store(cfg).audit(internal_key, rec)
        return
    p = cfg.out_dir / internal_key / "commit-log.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(redact(json.dumps(rec, ensure_ascii=False)) + "\n")


def _qerr(e: Exception) -> ApiError:
    msg = redact(str(e))
    if "refused the API key" in msg:
        return ApiError("QMETRY_AUTH", "QMetry rejected the API key in .env.", 502)
    return ApiError("QMETRY_ERROR", msg, 502, retry=True)


def plan_json(plan: Q.Plan, cfg) -> dict:
    items = []
    for i in plan.items:
        ex = i.get("existing") or {}
        items.append({"case_id": i["case_id"], "action": i["action"], "story": i["story"], "folder": i["folder"],
                      "qmetry_key": ex.get("key"), "fields": i["fields"]})
    return {"code": plan.code, "project_key": plan.project_key, "counts": plan.counts(), "items": items,
            "problems": plan.problems, "notes": plan.notes, "folders_to_create": plan.folders_to_create,
            "labels_to_create": plan.labels_to_create, "blocking": bool(plan.problems),
            "push_enabled": push_enabled(cfg)}


def preview_story(cfg, internal_key: str, client=None, jira_exists="auto") -> dict:
    """Read-only: what a push of this story would do, plus its approval code."""
    try:
        plan = Q.preview(cfg, stories=[internal_key], client=client, jira_exists=jira_exists)
    except Q.QMetryError as e:
        raise _qerr(e) from None
    out = plan_json(plan, cfg)
    audit(cfg, internal_key, action="preview", code=plan.code, counts=out["counts"])
    return out


def commit_story(cfg, internal_key: str, code: str, approve, *, log=print, client=None, jira_exists="auto") -> dict:
    """Push the previewed story. Needs approve=True, a matching code and the push switches on."""
    if approve is not True:
        raise ApiError("APPROVAL_REQUIRED", "Approval is required to commit.", 400)
    if not code:
        raise ApiError("PREVIEW_INVALID", "Preview the story first.", 409)
    audit(cfg, internal_key, action="approved", code=code)
    if not push_enabled(cfg):
        audit(cfg, internal_key, action="dry_run", code=code, result="nothing sent")
        return {"dry_run": True, "message": "QMetry push is off. Nothing was sent."}
    before = set((Q.load_map(cfg).get("cases") or {}))
    try:
        done = Q.push(cfg, approve=code, stories=[internal_key], client=client, jira_exists=jira_exists, log=log)
    except Q.NotApproved as e:
        audit(cfg, internal_key, action="push", code=code, result="refused", message=str(e))
        raise ApiError("PREVIEW_INVALID", redact(str(e)), 409) from None
    except Q.QMetryError as e:
        added = set((Q.load_map(cfg).get("cases") or {})) - before
        audit(cfg, internal_key, action="push", code=code, result="partial" if added else "failed", message=str(e))
        err = _qerr(e)
        err.extra["partial"] = bool(added)
        raise err from None
    counts = {k: done[k] for k in ("created", "updated", "skipped")}
    audit(cfg, internal_key, action="push", code=code, result="done", counts=counts)
    return {"dry_run": False, **counts}


def case_states(cfg, internal_key: str, cases: list[dict]) -> dict[str, dict]:
    """Offline: new / committed / changed per case, from qmetry-map.json and main's content hash."""
    known = Q.load_map(cfg).get("cases") or {}
    out = {}
    for c in cases:
        rec = known.get(c["id"])
        if not rec:
            out[c["id"]] = {"state": "new", "qmetry_key": None}
            continue
        c2 = {**c, "_story": internal_key}
        try:
            h = Q.content_hash(Q.fields_for(c2, cfg), Q.folder_for(c2, cfg), Q.story_key_for(c2, cfg))
        except (KeyError, TypeError):
            h = None
        out[c["id"]] = {"state": "committed" if h == rec.get("hash") else "changed",
                        "qmetry_key": rec.get("key"), "committed_at": rec.get("pushed_at")}
    return out
