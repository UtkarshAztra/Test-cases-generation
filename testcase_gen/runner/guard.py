"""Safety guard (spec 04 §3): enforced in code, never in prompts.

- Never Approve: `before_click` resolves the element's accessible name/text/value and raises on a
  case-insensitive `run.never_click` match; `install()` routes every request of the browser context
  and aborts those matching `run.blocked_requests` (URL glob or URL/body substring) and, as a
  built-in safety net, any non-GET request whose URL contains a `never_click` word.
- Wrong sign-ins: `record_signin(False)` is called BEFORE a wrong sign-in is sent and raises when it
  would exceed `run.max_wrong_signins` in a row.
- Hosts: `check_host(url)` allows only `run.allowed_hosts`; navigations elsewhere are aborted.
Any `SafetyAbort` aborts the whole run (exit 2).
"""
from __future__ import annotations

from datetime import datetime, timezone
from fnmatch import fnmatch
from urllib.parse import urlparse

from testcase_gen.agent.trace import redact

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

_NAMES_JS = r"""
els => els.map(e => {
  const out = [];
  const c = e.closest('button,a,[role=button],[role=menuitem],[role=tab],[role=option],label,summary') || e;
  for (const x of new Set([e, c])) {
    for (const a of ['aria-label', 'title', 'alt', 'value', 'name', 'data-action']) out.push(x.getAttribute(a) || '');
    out.push(x.innerText || x.textContent || '');
    if ('value' in x && typeof x.value === 'string') out.push(x.value);
    const lb = x.getAttribute('aria-labelledby');
    if (lb) for (const id of lb.split(/\s+/)) { const t = document.getElementById(id); if (t) out.push(t.textContent || ''); }
    if (x.labels) for (const l of x.labels) out.push(l.textContent || '');
  }
  return out;
})
"""


class SafetyAbort(Exception):
    """A safety rule was hit. The run must stop (exit 2)."""


class Guard:
    def __init__(self, cfg, context=None):
        run = cfg.run
        self.cfg = cfg
        self.context = context
        self.never_click = [w.lower() for w in (run.never_click or []) if w]
        self.blocked_requests = [p for p in (run.blocked_requests or []) if p]
        self.allowed_hosts = [h for h in (run.allowed_hosts or []) if h]
        self.max_wrong = int(run.max_wrong_signins)
        self.timeout_ms = int(run.get("step_timeout_ms", 15000) or 15000)
        self.wrong_in_a_row = 0
        self.max_seen = 0
        self.log: list[dict] = []
        self.aborted: SafetyAbort | None = None
        self._contexts: list = []

    # ---- log -----------------------------------------------------------------------------------
    def _event(self, event: str, **kw) -> dict:
        rec = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "event": event,
               **{k: redact(v) if isinstance(v, str) else v for k, v in kw.items()}}
        self.log.append(rec)
        return rec

    def _abort(self, event: str, message: str, **kw) -> SafetyAbort:
        self._event(event, message=message, **kw)
        err = SafetyAbort(redact(message))
        if self.aborted is None:
            self.aborted = err
        return err

    def raise_if_aborted(self) -> None:
        if self.aborted is not None:
            raise self.aborted

    # ---- hosts ---------------------------------------------------------------------------------
    def host_allowed(self, url: str) -> bool:
        u = urlparse(url)
        if u.scheme not in ("http", "https") or not u.hostname:
            return False
        host, netloc = u.hostname.lower(), u.netloc.lower().rsplit("@", 1)[-1]
        for pat in self.allowed_hosts:
            p = pat.lower()
            if "://" in p:
                pu = urlparse(p)
                p = pu.netloc or pu.path
            if fnmatch(host, p) or fnmatch(netloc, p):
                return True
        return False

    def check_host(self, url: str) -> None:
        if not self.allowed_hosts:
            raise self._abort("host_refused", "run.allowed_hosts is empty: refusing to open any address")
        if not self.host_allowed(url):
            host = urlparse(url).hostname or url
            raise self._abort("host_refused", f"host {host} is not in run.allowed_hosts")

    # ---- network -------------------------------------------------------------------------------
    def install(self, context=None) -> "Guard":
        ctx = context or self.context
        if ctx is None:
            raise ValueError("Guard.install needs a browser context")
        if self.context is None:
            self.context = ctx
        ctx.route("**/*", self._on_route)
        self._contexts.append(ctx)
        self._event("installed")
        return self

    def blocked_reason(self, url: str, method: str = "GET", body: str | None = None) -> str | None:
        lu = url.lower()
        lb = (body or "").lower()
        for pat in self.blocked_requests:
            p = pat.lower()
            if any(ch in p for ch in "*?["):
                if fnmatch(lu, p):
                    return f"request matches blocked pattern {pat!r}"
            elif p in lu or (lb and p in lb):
                return f"request matches blocked pattern {pat!r}"
        if method.upper() not in SAFE_METHODS:
            path = urlparse(lu).path
            for w in self.never_click:
                if w in path:
                    return f"{method.upper()} request to a {w!r} address"
        return None

    def _on_route(self, route, request) -> None:
        url = request.url
        try:
            body = request.post_data
        except Exception:  # noqa: BLE001  (binary body)
            body = None
        reason = self.blocked_reason(url, request.method, body)
        if reason is None and url.startswith(("http://", "https://")):
            try:
                is_nav = request.is_navigation_request()
            except Exception:  # noqa: BLE001
                is_nav = False
            if is_nav and not self.host_allowed(url):
                reason = f"navigation to a host not in run.allowed_hosts ({urlparse(url).hostname})"
        if reason:
            self._abort("request_blocked", reason, url=url, method=request.method)
            route.abort("blockedbyclient")
        else:
            route.continue_()

    # ---- clicks --------------------------------------------------------------------------------
    def element_names(self, locator) -> list[str]:
        try:
            if locator.count() == 0:
                locator.first.wait_for(state="attached", timeout=self.timeout_ms)
        except Exception:  # noqa: BLE001  - nothing to click; the click itself will fail
            return []
        names = [str(x) for vals in (locator.evaluate_all(_NAMES_JS) or []) for x in vals]
        try:
            n = min(locator.count(), 5)
            for i in range(n):
                names.append(locator.nth(i).aria_snapshot(timeout=self.timeout_ms))
        except Exception:  # noqa: BLE001  - aria_snapshot is an extra source only
            pass
        return [x for x in names if x]

    def check_text(self, *texts) -> None:
        """Raise when any text matches never_click (used for names known before resolving)."""
        for t in texts:
            if isinstance(t, str):
                lt = t.lower()
                for w in self.never_click:
                    if w in lt:
                        raise self._abort("blocked_click", f"click on {w!r} refused", name=t[:80])

    def before_click(self, locator) -> None:
        self.raise_if_aborted()
        for name in self.element_names(locator):
            ln = " ".join(name.split()).lower()
            for w in self.never_click:
                if w in ln:
                    raise self._abort("blocked_click", f"click on {w!r} refused", name=" ".join(name.split())[:80])

    # ---- sign-ins ------------------------------------------------------------------------------
    def record_signin(self, ok: bool) -> None:
        """Call BEFORE sending a sign-in. ok=False counts a wrong sign-in in a row."""
        self.raise_if_aborted()
        if ok:
            self.reset_after_correct()
            return
        if self.wrong_in_a_row + 1 > self.max_wrong:
            raise self._abort("wrong_signin_limit",
                              f"wrong sign-in {self.wrong_in_a_row + 1} in a row would exceed the limit of "
                              f"{self.max_wrong}")
        self.wrong_in_a_row += 1
        self.max_seen = max(self.max_seen, self.wrong_in_a_row)
        self._event("wrong_signin", in_a_row=self.wrong_in_a_row)

    def record_not_sent(self, why: str) -> None:
        """A submit the page refuses before sending (empty field): logged, not counted as wrong."""
        self._event("signin_not_sent", reason=why)

    def reset_after_correct(self) -> None:
        if self.wrong_in_a_row:
            self._event("correct_signin_reset", was=self.wrong_in_a_row)
        self.wrong_in_a_row = 0

    # ---- summary -------------------------------------------------------------------------------
    def counts(self) -> dict:
        ev = [e["event"] for e in self.log]
        return {"approve_clicks_blocked": ev.count("blocked_click"),
                "requests_blocked": ev.count("request_blocked"),
                "hosts_refused": ev.count("host_refused"),
                "max_wrong_signins_in_a_row": self.max_seen,
                "aborted": self.aborted is not None}
