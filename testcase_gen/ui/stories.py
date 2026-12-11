"""Story list and detail for the UI, on top of agent/jira_source (no new Jira client).

Jira keys (KAN-4) are what the person sees. The agent keeps its own internal keys (AUR-201) when the
story key map has one, exactly like pipeline.read_story does, so case IDs and the eval set stay the same.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from testcase_gen.agent import jira_source as js
from testcase_gen.agent.read_story import InputStop
from testcase_gen.agent.trace import redact

from .errors import ApiError


def key_maps(cfg) -> tuple[dict[str, str], dict[str, str]]:
    """(jira -> internal, internal -> jira). Unmapped keys map to themselves (callers use .get(k, k))."""
    internal_to_jira = js.story_key_map(cfg)
    return {v: k for k, v in internal_to_jira.items()}, dict(internal_to_jira)


def internal_key(cfg, jira_key: str) -> str:
    return key_maps(cfg)[0].get(jira_key, jira_key)


def jira_key(cfg, internal: str) -> str:
    return key_maps(cfg)[1].get(internal, internal)


def jira_error(e: Exception) -> ApiError:
    msg = redact(str(e))
    if isinstance(e, js.StoryNotFound):
        return ApiError("STORY_NOT_FOUND", "Story not found in Jira.", 404)
    if "refused" in msg:
        return ApiError("JIRA_AUTH", "Jira rejected the login in .env. " + msg, 502)
    return ApiError("JIRA_UNAVAILABLE", "Could not reach Jira. " + msg, 502, retry=True)


def _jql(cfg) -> str:
    ui = cfg.to_dict().get("ui") or {}
    return ui.get("jql") or js.default_jql(cfg)


def _row(cfg, issue: dict, names: dict, to_internal: dict) -> dict:
    f = issue.get("fields") or {}
    key = issue.get("key", "")
    row = {"key": key, "internal_key": to_internal.get(key, key), "summary": f.get("summary", ""),
           "jira_status": (f.get("status") or {}).get("name", ""), "jira_type": (f.get("issuetype") or {}).get("name", ""),
           "jira_updated": f.get("updated"), "story": None, "input_stop": None, "warnings": []}
    try:
        warnings: list[str] = []
        row["story"] = js._convert(cfg, issue, names, knowledge_root=cfg.knowledge_dir, warnings=warnings)
        row["warnings"] = warnings
    except InputStop as e:
        row["input_stop"] = {"reason": redact(e.reason), "question": redact(e.question)}
    except ValueError as e:  # schema-invalid story input
        row["input_stop"] = {"reason": "story input is not valid", "question": redact(str(e))[:300]}
    return row


def cache_path(cfg) -> Path:
    return cfg.out_dir / "_ui" / "stories.json"


def _write_atomic(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def list_stories(cfg, client: js.JiraClient | None = None) -> dict:
    """Fetch the stories from Jira (read-only), convert each one separately, and cache the result."""
    try:
        client = client or js.client_from_config(cfg)
        issues, names = client.search(_jql(cfg), js._fields(cfg) + ["status", "updated"],
                                      max_results=int(js._jira(cfg).get("max_results") or 50))
    except (js.JiraError, js.StoryNotFound) as e:
        raise jira_error(e) from None
    to_internal, _ = key_maps(cfg)
    data = {"fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "stories": [_row(cfg, i, names, to_internal) for i in issues]}
    from testcase_gen.storage import backend, get_store
    if backend(cfg) != "files":
        get_store(cfg).save_ui_state("stories_cache", data)
    else:
        _write_atomic(cache_path(cfg), data)
    return data


def cached_stories(cfg) -> dict | None:
    from testcase_gen.storage import backend, get_store
    if backend(cfg) != "files":
        return get_store(cfg).ui_state("stories_cache")
    p = cache_path(cfg)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def stories(cfg, client=None, *, refresh: bool = False) -> dict:
    """Cached list unless refresh (or no cache). If Jira fails and a cache exists, return the cache."""
    cached = cached_stories(cfg)
    if cached and not refresh:
        return {**cached, "from_cache": True}
    try:
        return {**list_stories(cfg, client), "from_cache": False}
    except ApiError as e:
        if cached:
            return {**cached, "from_cache": True, "refresh_error": e.body()["error"]}
        raise


def find(cfg, key: str, client=None) -> dict:
    """One story row by Jira key (or internal key), from the cache or Jira."""
    data = stories(cfg, client)
    for r in data["stories"]:
        if key in (r["key"], r["internal_key"]):
            return r
    raise ApiError("STORY_NOT_FOUND", f"Story {key} is not in the list.", 404)
