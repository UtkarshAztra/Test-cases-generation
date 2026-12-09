"""Redaction and the JSONL trace writer.

Everything the agent writes (trace, logs, reports) goes through `redact()`:
registered secret values become [REDACTED:<NAME>], email-like strings become
[EMAIL]. Placeholders such as TEST_USER and $TEST_PASSWORD are kept.
"""
from __future__ import annotations

import json
import re
import secrets as _secrets
import threading
from datetime import datetime, timezone
from pathlib import Path

_SECRETS: dict[str, str] = {}
_LOCK = threading.Lock()
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
EXAMPLE_DOMAINS = ("example.com", "example.org", "example.net")   # reserved test domains (RFC 2606)


def register_secret(name: str, value: str) -> None:
    if value and len(value) >= 3:
        with _LOCK:
            _SECRETS[name] = value


def clear_secrets() -> None:
    with _LOCK:
        _SECRETS.clear()


def _mask_email(m) -> str:
    return "[EMAIL]"


def _mask_email_keep_examples(m) -> str:
    return m.group(0) if m.group(0).rsplit("@", 1)[-1].lower() in EXAMPLE_DOMAINS else "[EMAIL]"


def redact(text: str, keep_examples: bool = False) -> str:
    """Mask registered secrets, then email-like strings. keep_examples=True leaves made-up addresses at
    example.com/.org/.net readable (test data the scripts must type or check); secrets are masked first."""
    if not isinstance(text, str):
        text = str(text)
    with _LOCK:
        items = sorted(_SECRETS.items(), key=lambda kv: -len(kv[1]))
    for name, val in items:
        if val in text:
            text = text.replace(val, f"[REDACTED:{name}]")
        # also catch JSON-escaped forms
        esc = json.dumps(val)[1:-1]
        if esc != val and esc in text:
            text = text.replace(esc, f"[REDACTED:{name}]")
    return EMAIL_RE.sub(_mask_email_keep_examples if keep_examples else _mask_email, text)


def redact_obj(obj, keep_examples: bool = False):
    """Redact every string inside a JSON-like object."""
    return json.loads(redact(json.dumps(obj, ensure_ascii=False), keep_examples))


def new_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + _secrets.token_hex(3)


class Trace:
    """Append-only JSONL trace; every line passes through redact()."""

    def __init__(self, run_id: str, path: str | Path):
        self.run_id = run_id
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = open(self.path, "a", encoding="utf-8")
        self.records = 0

    def write(self, record: dict) -> None:
        rec = {"run_id": self.run_id, "ts": datetime.now(timezone.utc).isoformat(), **record}
        line = redact(json.dumps(rec, ensure_ascii=False, default=str))
        self._fh.write(line + "\n")
        self._fh.flush()
        self.records += 1

    def close(self) -> None:
        if not self._fh.closed:
            self._fh.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class NullTrace:
    run_id = "none"
    records = 0

    def write(self, record: dict) -> None:
        self.records += 1

    def close(self) -> None:
        pass
