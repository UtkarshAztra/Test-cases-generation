"""Local fixture site for runner tests (127.0.0.1 only, never the dev site).

Endpoints: GET / /login /supply (index.html), GET /api/rows?window=plan|flex, POST /api/login,
POST /api/save, POST /api/approve, GET /api/stats. Counters live in `Site.state`.
Set `site.state["fault"] = "silent"` to make Save answer 200 without storing anything
("silent_after_first": only the first Save is stored).
"""
from __future__ import annotations

import copy
import json
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
INITIAL_ROWS = {
    "plan": [
        {"key": "SKU-A", "rec": 10, "override": 5, "reason": "", "ignore": False},
        {"key": "SKU-B", "rec": 20, "override": 7, "reason": "", "ignore": False},
    ],
    "flex": [
        {"key": "SKU-F1", "rec": 3, "override": 1, "reason": "", "ignore": True},
    ],
}


class Site:
    def __init__(self, user: str = "tester@example.com", password: str = "Fixture-Pass-123"):
        self.user = user
        self.password = password
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        self.state = {"approve": 0, "login_ok": 0, "login_fail": 0, "save": 0, "fault": None,
                      "login_error": "Login failed", "rows": copy.deepcopy(INITIAL_ROWS)}

    @property
    def approve_count(self) -> int:
        return self.state["approve"]


def _handler(site: Site):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # silence
            pass

        def _send(self, code: int, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _json(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n) if n else b""
            try:
                return json.loads(raw or b"{}")
            except json.JSONDecodeError:
                return {}

        def do_GET(self):
            u = urlparse(self.path)
            if u.path in ("/", "/login", "/supply", "/index.html"):
                return self._send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
            if u.path == "/api/rows":
                w = (parse_qs(u.query).get("window") or ["plan"])[0]
                with site.lock:
                    return self._send(200, site.state["rows"].get(w, []))
            if u.path == "/api/stats":
                return self._send(200, {k: v for k, v in site.state.items() if k != "rows"})
            if u.path == "/favicon.ico":
                return self._send(204, b"", "image/x-icon")
            return self._send(404, {"error": "not found"})

        def do_POST(self):
            u = urlparse(self.path)
            body = self._json()
            with site.lock:
                st = site.state
                if u.path == "/api/approve":
                    st["approve"] += 1
                    return self._send(200, {"ok": True})
                if u.path == "/api/login":
                    if body.get("email", "").strip().lower() == site.user.lower() and body.get("password") == site.password:
                        st["login_ok"] += 1
                        return self._send(200, {"ok": True})
                    st["login_fail"] += 1
                    return self._send(401, {"error": st["login_error"]})
                if u.path == "/api/save":
                    st["save"] += 1
                    changes = body.get("changes") or []
                    if any((c.get("override") or 0) < 0 for c in changes):
                        return self._send(400, {"error": "Failed to save 1 of %d change(s)" % len(changes)})
                    if st["fault"] == "silent" or (st["fault"] == "silent_after_first" and st["save"] > 1):
                        return self._send(200, {"ok": True})
                    rows = {r["key"]: r for r in st["rows"].get(body.get("window", "plan"), [])}
                    for c in changes:
                        r = rows.get(c.get("key"))
                        if r is not None:
                            r["override"] = c.get("override", r["override"])
                            r["reason"] = c.get("reason", r["reason"])
                            r["ignore"] = bool(c.get("ignore", r["ignore"]))
                    return self._send(200, {"ok": True})
            return self._send(404, {"error": "not found"})

    return H


@contextmanager
def serve(site: Site | None = None):
    """Yield (base_url, site) for a server on 127.0.0.1:<free port>."""
    site = site or Site()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _handler(site))
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}", site
    finally:
        httpd.shutdown()
        httpd.server_close()
