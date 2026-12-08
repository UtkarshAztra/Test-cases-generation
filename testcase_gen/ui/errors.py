"""One error type for the UI backend; rendered as {"error": {code, message, question, retry}}."""
from __future__ import annotations

from testcase_gen.agent.trace import redact


class ApiError(Exception):
    def __init__(self, code: str, message: str = "", http: int = 400, *, question: str | None = None,
                 retry: bool = False, **extra):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = redact(message or code)
        self.http = http
        self.question = redact(question) if question else None
        self.retry = retry
        self.extra = extra

    def body(self) -> dict:
        e = {"code": self.code, "message": self.message, "question": self.question, "retry": self.retry}
        e.update(self.extra)
        return {"error": e}
