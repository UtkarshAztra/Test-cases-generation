"""Snapshot, restore and final compare (spec 04 §2 steps 5, 7, 10).

Locators live in SNAPSHOT_DEFAULTS (code defaults; config has no `run.snapshot` key). A restore is
only OK after the values were saved, the page reloaded and every value re-read and compared.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from testcase_gen.agent.trace import redact_obj

SNAPSHOT_DEFAULTS = {
    "path": "/supply",                                 # Supply Protection page, relative to AURORA_URL
    "windows": ["Plan window", "Flex window"],         # control-bar buttons
    "ready_text": "Planned Order Recommendations",
    "fields": {"Override": "value", "Reason": "value", "Ignore": "checked"},
    "save_button": "Save",                             # name starts with Save ("Save (2)")
    "timeout_ms": 15000,
}


def _spec(spec: dict | None) -> dict:
    return {**SNAPSHOT_DEFAULTS, **(spec or {})}


_INFLIGHT: dict[int, set] = {}


def _track(page) -> set:
    """Start counting the page's in-flight requests (once per page)."""
    key = id(page)
    if key not in _INFLIGHT:
        pending: set = set()
        page.on("request", lambda r: pending.add(r))
        page.on("response", lambda resp: pending.discard(resp.request))
        page.on("requestfinished", lambda r: pending.discard(r))
        page.on("requestfailed", lambda r: pending.discard(r))
        page.on("close", lambda *_: _INFLIGHT.pop(key, None))
        _INFLIGHT[key] = pending
    return _INFLIGHT[key]


def wait_quiet(page, timeout_ms: int = 15000, quiet_ms: int = 250) -> None:
    """Wait until no request has been in flight for quiet_ms (bounded by timeout_ms)."""
    pending = _track(page)
    waited, quiet = 0, 0
    step = 50
    while waited < timeout_ms and quiet < quiet_ms:
        page.wait_for_timeout(step)
        waited += step
        quiet = quiet + step if not pending else 0


def _settle(page, spec: dict) -> None:
    wait_quiet(page, spec["timeout_ms"])
    if spec.get("ready_text"):
        page.get_by_text(spec["ready_text"]).first.wait_for(timeout=spec["timeout_ms"])


def select_window(page, name: str | None, spec: dict | None = None) -> bool:
    spec = _spec(spec)
    if not name:
        return False
    _track(page)
    for role in ("button", "tab", "radio"):
        loc = page.get_by_role(role, name=name, exact=True)
        if loc.count():
            loc.first.click(timeout=spec["timeout_ms"])
            _settle(page, spec)
            return True
    return False


def data_rows(page):
    return page.get_by_role("row").filter(has=page.get_by_role("cell"))


def find_row(page, key: str):
    return data_rows(page).filter(has=page.get_by_role("cell", name=key, exact=True)).first


def row_key(row) -> str:
    return " ".join(row.get_by_role("cell").first.inner_text().split())


def read_field(row, label: str, kind: str = "value"):
    loc = row.get_by_label(label, exact=True)
    if loc.count() == 0:
        return None
    return loc.first.is_checked() if kind == "checked" else loc.first.input_value()


def write_field(row, label: str, value, kind: str = "value", timeout_ms: int = 15000) -> None:
    loc = row.get_by_label(label, exact=True).first
    if kind == "checked":
        loc.set_checked(bool(value), timeout=timeout_ms)
    else:
        loc.fill("" if value is None else str(value), timeout=timeout_ms)


def read_table(page, spec: dict | None = None) -> dict:
    spec = _spec(spec)
    out = {}
    rows = data_rows(page)
    for i in range(rows.count()):
        r = rows.nth(i)
        key = row_key(r)
        out[key] = {lab: read_field(r, lab, kind) for lab, kind in spec["fields"].items()}
    return out


def snapshot(page, cfg=None, *, out_path=None, spec: dict | None = None) -> dict:
    """{window name: {row key: {Override, Reason, Ignore}}} for every window found on the page."""
    spec = _spec(spec)
    _track(page)
    _settle(page, spec)
    snap: dict = {}
    for w in spec["windows"]:
        if select_window(page, w, spec):
            snap[w] = read_table(page, spec)
    if not snap:
        snap["_page"] = read_table(page, spec)
    if spec["windows"] and spec["windows"][0] in snap:
        select_window(page, spec["windows"][0], spec)
    if out_path:
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(redact_obj({"taken": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                            "windows": snap}), indent=1, ensure_ascii=False), encoding="utf-8")
    return snap


class NoteBook:
    """Values written down by `note_value`, per case, so they can be put back."""

    def __init__(self):
        self.entries: list[dict] = []
        self.last_mismatches: list[dict] = []

    def note(self, case: str, name: str, label: str, value, row_key: str, window: str | None = None,
             kind: str = "value") -> dict:
        e = {"case": case, "name": name, "label": label, "value": value, "row_key": row_key,
             "window": window, "kind": kind}
        self.entries = [x for x in self.entries if not (x["case"] == case and x["name"] == name
                                                         and x["label"] == label)]
        self.entries.append(e)
        return e

    def get(self, name: str, case: str | None = None, label: str | None = None) -> dict | None:
        for e in reversed(self.entries):
            if e["name"] == name and (case is None or e["case"] == case) and (label is None or e["label"] == label):
                return e
        return None

    def for_case(self, case: str | None = None) -> list[dict]:
        return [e for e in self.entries if case is None or e["case"] == case]

    def clear(self, case: str | None = None) -> None:
        self.entries = [e for e in self.entries if case is not None and e["case"] != case]

    def __len__(self) -> int:
        return len(self.entries)


def _same(a, b, kind: str) -> bool:
    if kind == "checked":
        return bool(a) == bool(b)
    return str("" if a is None else a).strip() == str("" if b is None else b).strip()


def restore_and_verify(page, notebook: NoteBook, *, case: str | None = None, guard=None,
                       spec: dict | None = None) -> bool:
    """Put noted values back, save, reload, re-read and compare. True only if every value matches."""
    spec = _spec(spec)
    _track(page)
    entries = notebook.for_case(case)
    notebook.last_mismatches = []
    if not entries:
        return True
    windows: dict = {}
    for e in entries:
        windows.setdefault(e.get("window"), []).append(e)
    try:
        for w, es in windows.items():
            select_window(page, w, spec)
            for e in es:
                write_field(find_row(page, e["row_key"]), e["label"], e["value"], e["kind"], spec["timeout_ms"])
            save = page.get_by_role("button", name=spec["save_button"]).first
            if save.count() and save.is_enabled():
                if guard is not None:
                    guard.before_click(save)
                save.click(timeout=spec["timeout_ms"])
                _settle(page, spec)
        page.reload()
        _settle(page, spec)
        for w, es in windows.items():
            select_window(page, w, spec)
            for e in es:
                now = read_field(find_row(page, e["row_key"]), e["label"], e["kind"])
                if not _same(now, e["value"], e["kind"]):
                    notebook.last_mismatches.append({**e, "after": now})
    except Exception as ex:  # noqa: BLE001 - any failure = not restored
        if guard is not None and getattr(guard, "aborted", None) is not None:
            raise
        notebook.last_mismatches.append({"error": f"{type(ex).__name__}: {str(ex)[:200]}"})
        return False
    if notebook.last_mismatches:
        return False
    notebook.clear(case)
    return True


def final_compare(before: dict, after: dict) -> list[dict]:
    """Differences between two snapshots ([] = identical)."""
    diffs = []
    for w in sorted(set(before) | set(after)):
        b, a = before.get(w) or {}, after.get(w) or {}
        for key in sorted(set(b) | set(a)):
            if key not in a:
                diffs.append({"window": w, "row": key, "field": None, "before": "row present", "after": "row missing"})
                continue
            if key not in b:
                diffs.append({"window": w, "row": key, "field": None, "before": "row missing", "after": "row present"})
                continue
            for f in sorted(set(b[key]) | set(a[key])):
                if b[key].get(f) != a[key].get(f):
                    diffs.append({"window": w, "row": key, "field": f, "before": b[key].get(f),
                                  "after": a[key].get(f)})
    return diffs
