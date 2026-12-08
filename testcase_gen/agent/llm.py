"""LLM client: one interface over the configured provider.

`complete_json(step, messages, schema)` -> dict, validated against a JSON schema,
retried with the validation error up to `llm.schema_retries`, every attempt
written (redacted) to the trace.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from jsonschema import Draft202012Validator

from testcase_gen.agent.trace import NullTrace

PROMPTS_DIR = Path(__file__).resolve().parents[1] / "prompts"
USER_MARK = "---user---"
PROMPT_FILE = {"reviewer": "review", "translator": "translate"}  # step name -> prompt file


class StepFailed(RuntimeError):
    def __init__(self, step: str, error: str):
        super().__init__(f"step {step!r} failed: {error}")
        self.step = step
        self.error = error


class BudgetExceeded(RuntimeError):
    pass


@dataclass
class LLMReply:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    finish_reason: str | None = None


class Adapter(Protocol):
    def chat(self, messages: list[dict], *, model: str, temperature: float, max_tokens: int,
             step: str | None = None) -> LLMReply: ...


class FakeAdapter:
    """Replays queued responses per step (tests). Responses may be str or dict."""

    def __init__(self, fixture_dir: str | Path | None = None):
        self.queues: dict[str, list] = {}
        self.calls: list[dict] = []
        if fixture_dir:
            for d in sorted(Path(fixture_dir).iterdir()):
                if d.is_dir():
                    for f in sorted(d.glob("*.json")):
                        self.queues.setdefault(d.name, []).append(f.read_text(encoding="utf-8"))

    def queue(self, step: str, *responses) -> "FakeAdapter":
        self.queues.setdefault(step, []).extend(responses)
        return self

    def responder(self, step: str, fn) -> "FakeAdapter":
        """fn(messages) -> str|dict, used when the queue for `step` is empty."""
        self.queues.setdefault(f"__fn__{step}", []).append(fn)
        return self

    def chat(self, messages, *, model, temperature, max_tokens, step=None) -> LLMReply:
        self.calls.append({"step": step, "model": model, "messages": messages})
        q = self.queues.get(step) or []
        if q:
            r = q.pop(0)
        elif self.queues.get(f"__fn__{step}"):
            r = self.queues[f"__fn__{step}"][0](messages)
        else:
            raise RuntimeError(f"FakeAdapter: no response queued for step {step!r}")
        text = r if isinstance(r, str) else json.dumps(r)
        return LLMReply(text=text, input_tokens=sum(len(m["content"]) for m in messages) // 4,
                        output_tokens=len(text) // 4, finish_reason="stop")


class DatabricksAdapter:
    """OpenAI-compatible Databricks model serving endpoint (auth: DATABRICKS_CONFIG_PROFILE)."""

    def __init__(self, timeout_s: int = 300, profile: str | None = None):
        from databricks.sdk import WorkspaceClient
        profile = os.environ.get("DATABRICKS_CONFIG_PROFILE") or profile
        self._ws = WorkspaceClient(profile=profile) if profile else WorkspaceClient()
        self._client = self._ws.serving_endpoints.get_open_ai_client()
        self._timeout = timeout_s
        self._no_temperature: set[str] = set()  # endpoints that reject `temperature`

    def chat(self, messages, *, model, temperature, max_tokens, step=None) -> LLMReply:
        last = None
        for attempt in range(3):  # transport retries (rate limits, 5xx)
            try:
                kw = dict(model=model, messages=messages, max_tokens=max_tokens, timeout=self._timeout)
                if model not in self._no_temperature:
                    kw["temperature"] = temperature
                r = self._client.chat.completions.create(**kw)
                ch = r.choices[0]
                content = ch.message.content
                if isinstance(content, list):  # some endpoints return content parts
                    content = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
                u = getattr(r, "usage", None)
                return LLMReply(text=content or "", input_tokens=getattr(u, "prompt_tokens", 0) or 0,
                                output_tokens=getattr(u, "completion_tokens", 0) or 0,
                                finish_reason=getattr(ch, "finish_reason", None))
            except Exception as e:  # noqa: BLE001
                last = e
                msg = str(e).lower()
                if "temperature" in msg and model not in self._no_temperature:
                    self._no_temperature.add(model)
                    continue
                if any(k in msg for k in ("429", "rate", "timeout", "503", "502", "temporarily")):
                    time.sleep(5 * (attempt + 1))
                    continue
                raise
        raise last  # type: ignore[misc]


def strip_fences(text: str) -> str:
    t = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        return m.group(1).strip()
    # take from first { or [ to the matching last } or ]
    starts = [i for i in (t.find("{"), t.find("[")) if i >= 0]
    if starts:
        s = min(starts)
        e = max(t.rfind("}"), t.rfind("]"))
        if e > s:
            return t[s:e + 1]
    return t


def _fill(template: str, ctx: dict, step: str) -> str:
    def rep(m):
        k = m.group(1).strip()
        if k not in ctx:
            raise KeyError(f"prompt {step!r}: missing variable {k!r}")
        v = ctx[k]
        return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, indent=1)
    return re.sub(r"\{\{\s*([A-Za-z0-9_]+)\s*\}\}", rep, template)


def render(step: str, ctx: dict) -> list[dict]:
    """prompts/_system.md + prompts/<step>.md (system part, ---user---, user part)."""
    common = (PROMPTS_DIR / "_system.md").read_text(encoding="utf-8")
    body = (PROMPTS_DIR / f"{step}.md").read_text(encoding="utf-8")
    if USER_MARK in body:
        sys_part, user_part = body.split(USER_MARK, 1)
    else:
        sys_part, user_part = "", body
    system = _fill(common + "\n\n" + sys_part, ctx, step).strip()
    user = _fill(user_part, ctx, step).strip()
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def prompt_hash(step: str) -> str:
    h = hashlib.sha256()
    for name in ("_system.md", f"{PROMPT_FILE.get(step, step)}.md"):
        p = PROMPTS_DIR / name
        if p.exists():
            h.update(p.read_bytes())
    return h.hexdigest()[:12]


class LLMClient:
    def __init__(self, cfg, adapter: Adapter, trace=None):
        self.cfg = cfg
        self.adapter = adapter
        self.trace = trace or NullTrace()
        self.calls = 0
        self.tokens_in = 0
        self.tokens_out = 0
        self.story: str | None = None
        self.prompt_hashes: dict[str, str] = {}
        self.replay = None  # resume.ReplayIndex: answer repeated calls from the trace on disk
        self.replayed = 0

    def start_story(self, story: str, trace=None, replay=None) -> None:
        self.story = story
        self.calls = 0
        self.replay = replay
        self.replayed = 0
        if trace is not None:
            self.trace = trace

    def _chat(self, step: str, model: str, msgs: list[dict]) -> tuple[LLMReply, dict]:
        """One model call, or its saved answer when resuming. Returns the reply and trace extras."""
        saved = self.replay.take(step, model, msgs) if self.replay is not None else None
        if saved is not None:
            self.replayed += 1
            return (LLMReply(text=saved.get("response") or "", input_tokens=int(saved.get("input_tokens") or 0),
                             output_tokens=int(saved.get("output_tokens") or 0),
                             finish_reason=saved.get("finish_reason")),
                    {"replayed": True, "latency_s": saved.get("latency_s")})
        t0 = time.time()
        reply = self.adapter.chat(msgs, model=model, temperature=float(self.cfg.llm.temperature),
                                  max_tokens=int(self.cfg.llm.max_output_tokens), step=step)
        return reply, {"latency_s": round(time.time() - t0, 2)}

    def complete_json(self, step: str, messages: list[dict], schema: dict | str, *,
                      model: str | None = None, extra_check=None) -> dict:
        """Call, parse, validate; on error re-ask with the error. extra_check(obj)->list[str]."""
        if isinstance(schema, str):
            from testcase_gen.agent.schemas import load as load_schema
            schema = load_schema(schema)
        validator = Draft202012Validator(schema)
        model = model or self.cfg.step_model(step)
        retries = int(self.cfg.llm.schema_retries)
        msgs = list(messages)
        self.prompt_hashes.setdefault(step, prompt_hash(step))
        last_err = ""
        for attempt in range(retries + 1):
            if self.calls >= int(self.cfg.llm.max_calls_per_story):
                raise BudgetExceeded(f"more than {self.cfg.llm.max_calls_per_story} LLM calls for {self.story}")
            self.calls += 1
            reply, extra = self._chat(step, model, msgs)
            self.tokens_in += reply.input_tokens
            self.tokens_out += reply.output_tokens
            obj, errors = None, []
            try:
                obj = json.loads(strip_fences(reply.text))
                errors = [f"{'/'.join(map(str, e.absolute_path)) or '<root>'}: {e.message}"
                          for e in sorted(validator.iter_errors(obj), key=lambda e: list(e.absolute_path))][:20]
                if not errors and extra_check:
                    errors = list(extra_check(obj) or [])
            except json.JSONDecodeError as e:
                errors = [f"invalid JSON: {e}"]
                if reply.finish_reason == "length":
                    errors.append("output was truncated (max tokens reached); return a shorter answer")
            self.trace.write({
                "story": self.story, "step": step, "attempt": attempt + 1, "model": model,
                "prompt_hash": self.prompt_hashes[step], "messages": msgs, "response": reply.text,
                "ok": not errors, "errors": errors, "input_tokens": reply.input_tokens,
                "output_tokens": reply.output_tokens, "finish_reason": reply.finish_reason, **extra})
            if not errors:
                return obj
            last_err = "; ".join(errors)
            msgs = msgs + [{"role": "assistant", "content": reply.text[:20000]},
                           {"role": "user", "content": "Your output was rejected:\n- " + "\n- ".join(errors)
                            + "\nReturn the corrected, complete JSON only."}]
        raise StepFailed(step, last_err)


def get_client(cfg, trace=None, adapter: Adapter | None = None) -> LLMClient:
    if adapter is None:
        p = cfg.llm.provider
        if p == "fake":
            adapter = FakeAdapter()
        elif p == "databricks":
            from testcase_gen.agent.config import load_env
            load_env()
            adapter = DatabricksAdapter(timeout_s=int(cfg.llm.get("timeout_s", 300)),
                                        profile=cfg.llm.get("databricks_profile"))
        else:
            raise ValueError(f"unknown llm.provider {p!r}")
    return LLMClient(cfg, adapter, trace)
