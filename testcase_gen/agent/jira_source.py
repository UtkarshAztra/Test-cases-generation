"""Jira input source: fetch stories from Jira Cloud (by key or JQL) and map them to story input.

The JSON file reader (read_story) stays the default; this module is used when
`input.source: jira`. Issues are fetched with the REST API v3, their rich-text
fields (Atlassian Document Format) are turned into plain text, and the result is
handed to `read_story.to_story_input`, so validation and the stop-with-a-question
rules are exactly the same as for the file input.

Where the story parts come from (first match wins):
  - Acceptance Criteria / Open Questions / Figma Link: a Jira field with that
    display name (any custom field id, found via `expand=names`), else a section
    of the Description that starts with a heading of that name.
  - Story sentence and notes: the Description before the first such heading.

Secrets (JIRA_URL, JIRA_USER, JIRA_API_TOKEN) are read only through
`config.secret`, which registers them for redaction. Nothing here logs them.
"""
from __future__ import annotations

import requests

from .config import MissingSecret, secret
from .read_story import FIELD_NAMES, field_ids, to_story_input

API = "/rest/api/3"
BASE_FIELDS = ["summary", "description", "labels", "components", "priority", "parent", "project", "issuetype"]
SECTION_PREFIX = "section:"


class JiraError(RuntimeError):
    """Jira could not be read (auth, network, bad JQL). Message never contains secrets."""


class StoryNotFound(KeyError):
    """The issue key does not exist in Jira (or the user cannot see it)."""


# ------------------------------------------------------------------ ADF -> text
def _inline(nodes) -> str:
    out = []
    for n in nodes or []:
        t = n.get("type")
        if t == "text":
            out.append(n.get("text", ""))
        elif t == "hardBreak":
            out.append("\n")
        elif t in ("mention", "emoji", "status", "date"):
            a = n.get("attrs") or {}
            out.append(str(a.get("text") or a.get("shortName") or a.get("timestamp") or ""))
        elif t == "inlineCard":
            out.append((n.get("attrs") or {}).get("url", ""))
        else:
            out.append(_inline(n.get("content")))
    return "".join(out)


def _list_items(node, numbered: bool) -> list[str]:
    start = int((node.get("attrs") or {}).get("order") or 1)
    lines = []
    for i, item in enumerate(node.get("content") or []):
        text = "\n".join(_block(c) for c in item.get("content") or []).strip()
        prefix = f"{start + i}. " if numbered else "- "
        lines.append(prefix + text)
    return lines


def _block(node) -> str:
    t = node.get("type")
    if t in ("paragraph", "heading"):
        return _inline(node.get("content"))
    if t == "orderedList":
        return "\n".join(_list_items(node, True))
    if t == "bulletList":
        return "\n".join(_list_items(node, False))
    if t == "codeBlock":
        return _inline(node.get("content"))
    if t == "rule":
        return ""
    return "\n\n".join(_block(c) for c in node.get("content") or [] if isinstance(c, dict))


def adf_to_text(value) -> str:
    """Plain text from an ADF document (or pass a plain string through).

    Paragraphs are separated by a blank line; ordered list items become '1. …' lines,
    which is the format read_story expects for acceptance criteria and open questions."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if not isinstance(value, dict):
        return str(value)
    return "\n\n".join(b for b in (_block(n) for n in value.get("content") or []) if b.strip()).strip()


def split_sections(adf) -> tuple[str, dict[str, str]]:
    """Description ADF -> (text before the first known heading, {canonical heading: section text}).

    Known headings are FIELD_NAMES (case-insensitive, trailing ':' ignored). Other headings
    stay in the text of the section they are in."""
    if not isinstance(adf, dict):
        return adf_to_text(adf), {}
    canon = {n.lower(): n for n in FIELD_NAMES}
    head, sections, current = [], {}, None
    for node in adf.get("content") or []:
        if node.get("type") == "heading":
            name = _inline(node.get("content")).strip().rstrip(":").strip().lower()
            if name in canon:
                current = canon[name]
                sections.setdefault(current, [])
                continue
        text = _block(node)
        if text.strip():
            (sections[current] if current else head).append(text)
    return "\n\n".join(head).strip(), {k: "\n".join(v).strip() for k, v in sections.items()}


# ------------------------------------------------------------------ client
class JiraClient:
    def __init__(self, base_url: str, user: str, token: str, *, timeout_s: float = 30, session=None):
        self.base = base_url.rstrip("/")
        self.timeout = timeout_s
        self.s = session or requests.Session()
        self.s.auth = (user, token)
        self.s.headers.update({"Accept": "application/json"})

    def _get(self, path: str, params: dict) -> dict:
        try:
            r = self.s.get(self.base + API + path, params=params, timeout=self.timeout)
        except requests.RequestException as e:
            raise JiraError(f"cannot reach Jira: {type(e).__name__}") from None
        if r.status_code in (401, 403):
            raise JiraError(f"Jira refused the request (HTTP {r.status_code}): check JIRA_USER / JIRA_API_TOKEN "
                            "and that the user can browse the project")
        if r.status_code == 404:
            raise StoryNotFound(f"not found in Jira (or no permission to see it): {path}")
        if r.status_code >= 400:
            msgs = []
            try:
                body = r.json()
                msgs = list(body.get("errorMessages") or []) + [f"{k}: {v}" for k, v in (body.get("errors") or {}).items()]
            except ValueError:
                pass
            raise JiraError(f"Jira error HTTP {r.status_code}: {'; '.join(msgs)[:300] or 'no details'}")
        return r.json()

    def issue(self, key: str, fields: list[str] | None = None) -> tuple[dict, dict]:
        """One issue -> (issue JSON, names map)."""
        d = self._get(f"/issue/{key}", {"fields": ",".join(fields or ["*all"]), "expand": "names"})
        return d, d.get("names") or {}

    def search(self, jql: str, fields: list[str] | None = None, max_results: int = 50) -> tuple[list[dict], dict]:
        """All issues for a JQL query (follows nextPageToken) -> (issues, names map)."""
        issues, names, token = [], {}, None
        while True:
            params = {"jql": jql, "fields": ",".join(fields or ["*all"]), "expand": "names",
                      "maxResults": max_results}
            if token:
                params["nextPageToken"] = token
            d = self._get("/search/jql", params)
            issues += d.get("issues") or []
            names.update(d.get("names") or {})
            token = d.get("nextPageToken")
            if not token or d.get("isLast", True):
                return issues, names


def client_from_config(cfg, session=None) -> JiraClient:
    try:
        url, user, token = secret("JIRA_URL", cfg), secret("JIRA_USER", cfg), secret("JIRA_API_TOKEN", cfg)
    except MissingSecret as e:
        raise JiraError(f"{e}: Jira input needs JIRA_URL, JIRA_USER and JIRA_API_TOKEN in .env") from None
    return JiraClient(url, user, token, timeout_s=float(_jira(cfg).get("timeout_s") or 30), session=session)


# ------------------------------------------------------------------ mapping
def _jira(cfg) -> dict:
    return cfg.to_dict().get("jira") or {}


def to_raw_issue(issue: dict, names: dict, *, drop_labels=(), product: str | None = None) -> tuple[dict, dict]:
    """A v3 Jira issue -> (issue in the file reader's shape, names map for read_story.field_ids)."""
    f = dict(issue.get("fields") or {})
    desc_text, sections = split_sections(f.get("description"))
    ids = field_ids(names)
    out_names = dict(names)
    for canon in FIELD_NAMES:
        fid = ids.get(canon)
        val = adf_to_text(f.get(fid)).strip() if fid else ""
        if not val and canon in sections:
            fid = SECTION_PREFIX + canon
            val = sections[canon]
        if fid and val:
            f[fid] = val
            out_names[fid] = canon
        elif fid:
            f.pop(fid, None)
    f["description"] = desc_text
    drop = {x.lower() for x in drop_labels or ()}
    f["labels"] = [x for x in (f.get("labels") or []) if x.lower() not in drop]
    if product:
        f["project"] = {**(f.get("project") or {}), "name": product}
    return {"key": issue.get("key", ""), "fields": f}, out_names


def _fields(cfg) -> list[str]:
    extra = _jira(cfg).get("extra_fields") or []
    return BASE_FIELDS + list(extra) + ["*navigable"]


def _convert(cfg, issue, names, *, knowledge_root, assumptions_only=False, warnings=None) -> dict:
    j = _jira(cfg)
    raw, nm = to_raw_issue(issue, names, drop_labels=j.get("drop_labels") or [], product=j.get("product"))
    return to_story_input(raw, field_ids(nm), knowledge_root=knowledge_root, assumptions_only=assumptions_only,
                          warnings=warnings)


def default_jql(cfg) -> str:
    j = _jira(cfg)
    if j.get("jql"):
        return j["jql"]
    if j.get("project_key"):
        return f"project = {j['project_key']} ORDER BY key"
    raise JiraError("set jira.jql or jira.project_key in agent.yaml")


def story_key_map(cfg) -> dict[str, str]:
    """Old story key (AUR-201) -> Jira key (KAN-4): jira.key_map, overridden by jira.key_map_file if it exists."""
    import json
    from .config import REPO_ROOT
    from pathlib import Path
    j = _jira(cfg)
    m = dict(j.get("key_map") or {})
    f = j.get("key_map_file")
    if f:
        p = Path(f) if Path(f).is_absolute() else REPO_ROOT / f
        if p.exists():
            m.update(json.loads(p.read_text(encoding="utf-8")))
    return m


def story_keys(cfg, jql: str | None = None, client: JiraClient | None = None) -> list[str]:
    client = client or client_from_config(cfg)
    issues, _ = client.search(jql or default_jql(cfg), fields=["summary"],
                              max_results=int(_jira(cfg).get("max_results") or 50))
    return [i["key"] for i in issues]


def read_one(cfg, key: str, *, knowledge_root, assumptions_only: bool = False, warnings: list | None = None,
             client: JiraClient | None = None) -> dict:
    """Fetch one issue by key and return schema-valid story input (raises InputStop like the file reader)."""
    client = client or client_from_config(cfg)
    issue, names = client.issue(key, _fields(cfg))
    return _convert(cfg, issue, names, knowledge_root=knowledge_root, assumptions_only=assumptions_only,
                    warnings=warnings)


def read_jql(cfg, jql: str | None = None, *, knowledge_root, assumptions_only: bool = False,
             client: JiraClient | None = None) -> dict[str, dict]:
    """Every issue matching the JQL -> story input, keyed by issue key."""
    client = client or client_from_config(cfg)
    issues, names = client.search(jql or default_jql(cfg), _fields(cfg),
                                  max_results=int(_jira(cfg).get("max_results") or 50))
    return {i["key"]: _convert(cfg, i, names, knowledge_root=knowledge_root, assumptions_only=assumptions_only)
            for i in issues}
