"""Background jobs for the UI: generation (pipeline.generate + export) and QMetry commit (qmetry.push).

Progress comes from the `step` argument every LLM call already passes to the adapter, so the agent
code is not changed. One active job per story.
"""
from __future__ import annotations

import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from testcase_gen.agent.llm import BudgetExceeded, LLMClient, StepFailed, get_client
from testcase_gen.agent.read_story import InputStop
from testcase_gen.agent.trace import redact

from . import push, store
from .errors import ApiError

STEPS = [("read", "Reading story"), ("page_model", "Page model"), ("map_ui", "Mapping UI"), ("plan", "Planning"),
         ("write", "Writing cases"), ("reviewer", "Reviewing"), ("export", "Saving files")]
STEP_INDEX = {k: i for i, (k, _) in enumerate(STEPS)}
LINE_RE = re.compile(r"\b(created|updated)\s+([A-Z][A-Z0-9]*-\d+-TC\d+)\s+->\s+(\S+)")


class JobCancelled(Exception):
    pass


class ProgressAdapter:
    """Wraps the real LLM adapter: records the current step, stops at the next call when cancelled."""

    def __init__(self, inner, job: dict, cancel: threading.Event):
        self.inner, self.job, self.cancel = inner, job, cancel

    def chat(self, messages, *, model, temperature, max_tokens, step=None):
        if self.cancel.is_set():
            raise JobCancelled("cancelled")
        if step in STEP_INDEX:
            set_step(self.job, step)
        self.job["llm_calls"] = self.job.get("llm_calls", 0) + 1
        return self.inner.chat(messages, model=model, temperature=temperature, max_tokens=max_tokens, step=step)


def set_step(job: dict, step: str) -> None:
    i = STEP_INDEX[step]
    if i >= job.get("step_index", 0):
        job.update(step=step, step_label=STEPS[i][1], step_index=i)
        if step == "reviewer":
            job["review_calls"] = job.get("review_calls", 0) + 1


def _error(code, message, question=None, retry=True) -> dict:
    return {"code": code, "message": redact(message), "question": redact(question) if question else None, "retry": retry}


class JobRegistry:
    """Holds jobs in memory. Injectable parts (for tests): adapter_factory, qmetry_client, jira_exists."""

    def __init__(self, cfg, *, adapter_factory=None, qmetry_client=None, jira_exists="auto"):
        self.cfg = cfg
        ui = cfg.to_dict().get("ui") or {}
        self.gen_pool = ThreadPoolExecutor(max_workers=int(ui.get("max_generate_jobs") or 2), thread_name_prefix="gen")
        self.commit_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="commit")
        self.adapter_factory = adapter_factory or (lambda c: get_client(c).adapter)
        self.qmetry_client = qmetry_client
        self.jira_exists = jira_exists
        self.jobs: dict[str, dict] = {}
        self.cancels: dict[str, threading.Event] = {}
        self.lock = threading.Lock()
        self.last = self._recover()

    # ------------------------------------------------------------ state
    def _recover(self) -> dict:
        """Jobs that were running when the server stopped are failed now (the person can start over)."""
        states = store.load_job_states(self.cfg)
        changed = False
        for k, j in states.items():
            if j.get("state") in ("queued", "running"):
                j.update(state="failed", error=_error("INTERRUPTED", "The server stopped while this was running."))
                changed = True
        if changed:
            for j in states.values():
                store.save_job_state(self.cfg, j)
        return states

    def get(self, job_id: str) -> dict:
        j = self.jobs.get(job_id)
        if not j:
            raise ApiError("JOB_NOT_FOUND", "Job not found.", 404)
        return self.view(j)

    def view(self, j: dict) -> dict:
        v = {k: v for k, v in j.items() if not k.startswith("_")}
        end = j.get("_ended") or time.time()
        v["elapsed_s"] = round(end - j["_t0"], 1)
        v["steps_total"] = len(STEPS)
        return v

    def active_for(self, internal_key: str) -> dict | None:
        for j in self.jobs.values():
            if j["internal_key"] == internal_key and j["state"] in ("queued", "running"):
                return j
        return None

    def last_for(self, internal_key: str) -> dict | None:
        return self.last.get(internal_key)

    def _new(self, kind, key, internal_key, **extra) -> dict:
        with self.lock:
            if self.active_for(internal_key):
                raise ApiError("JOB_RUNNING", "Something is already running for this story.", 409)
            jid = f"{kind[:3]}-{internal_key}-{uuid.uuid4().hex[:8]}"
            j = {"job_id": jid, "kind": kind, "key": key, "internal_key": internal_key, "state": "queued",
                 "started_at": store.now(), "_t0": time.time(), "error": None, "result": None, **extra}
            self.jobs[jid] = j
            self.cancels[jid] = threading.Event()
        return j

    def _finish(self, j, state, error=None, result=None):
        j.update(state=state, error=error, result=result, ended_at=store.now())
        j["_ended"] = time.time()
        self.last[j["internal_key"]] = {k: j.get(k) for k in ("job_id", "kind", "state", "error")}
        store.save_job_state(self.cfg, j)

    def cancel(self, job_id: str) -> dict:
        j = self.jobs.get(job_id)
        if not j:
            raise ApiError("JOB_NOT_FOUND", "Job not found.", 404)
        if j["kind"] != "generate":
            raise ApiError("CANNOT_CANCEL", "A commit cannot be cancelled once approved.", 409)
        self.cancels[job_id].set()
        return self.view(j)

    # ------------------------------------------------------------ generate
    def start_generate(self, key: str, internal_key: str, *, assumptions_only: bool = False) -> dict:
        j = self._new("generate", key, internal_key, step="read", step_label=STEPS[0][1], step_index=0,
                      cases_so_far=[])
        store.save_job_state(self.cfg, j)
        self.gen_pool.submit(self._run_generate, j, assumptions_only)
        return self.view(j)

    def _run_generate(self, j, assumptions_only):
        from testcase_gen.agent import pipeline
        from testcase_gen.agent.human_loop import collect_questions
        from testcase_gen.storage import get_store
        cfg, key, cancel = self.cfg, j["internal_key"], self.cancels[j["job_id"]]
        j["state"] = "running"
        try:
            client = LLMClient(cfg, ProgressAdapter(self.adapter_factory(cfg), j, cancel))
            r = pipeline.generate(key, cfg, client=client, assumptions_only=assumptions_only)
            if cancel.is_set():
                raise JobCancelled("cancelled")
            set_step(j, "export")
            pipeline.export_results([r], cfg)
            try:
                collect_questions([r], path=cfg.knowledge_dir / "decisions" / "questions.json", store=get_store(cfg))
            except Exception:  # noqa: BLE001 - questions are a side output; never fail the run for them
                pass
            data = store.load_testcases(cfg, key)
            store.save_testcases(cfg, key, data, "agent", history=False)
            j["cases_so_far"] = [{"id": c["id"], "summary": c["summary"], "priority": c["priority"]} for c in r.cases]
            covered = {a for c in r.cases for a in c.get("covers", [])} & set(r.acs)
            self._finish(j, "done", result={"case_count": len(r.cases), "acs_covered": f"{len(covered)}/{len(r.acs)}",
                                            "issues": len(r.issues), "open_flags": len(r.open_flags),
                                            "changes": r.changes})
        except InputStop as e:
            self._finish(j, "stopped", _error("INPUT_STOP", e.reason, e.question, retry=True))
        except Exception as e:  # noqa: BLE001 - every failure becomes a plain job error
            if cancel.is_set():
                self._finish(j, "cancelled")
            elif isinstance(e, StepFailed):
                self._finish(j, "failed", _error("STEP_FAILED", f"Generation failed at step {j.get('step_label')}. {e}"))
            elif isinstance(e, BudgetExceeded):
                self._finish(j, "failed", _error("BUDGET_EXCEEDED", f"The LLM call budget ran out. {e}"))
            elif isinstance(e, ValueError) and "auth" in str(e).lower():
                prof = cfg.llm.get("databricks_profile") or "DEFAULT"
                self._finish(j, "failed", _error("LLM_AUTH", "Databricks login expired. Run `databricks auth login "
                                                 f"--profile {prof}` and try again."))
            else:
                self._finish(j, "failed", _error("INTERNAL", f"{type(e).__name__}: {e}"[:400]))

    # ------------------------------------------------------------ commit
    def start_commit(self, key: str, internal_key: str, code: str, preview: dict) -> dict:
        items = [{"case_id": i["case_id"], "action": i["action"], "state": "sending", "qmetry_key": i.get("qmetry_key")}
                 for i in preview["items"] if i["action"] != "skip"]
        j = self._new("commit", key, internal_key, code=code, items=items, lines=[])
        store.save_job_state(self.cfg, j)
        self.commit_pool.submit(self._run_commit, j)
        return self.view(j)

    def _run_commit(self, j):
        j["state"] = "running"
        by_id = {i["case_id"]: i for i in j["items"]}

        def log(line):
            line = redact(str(line))
            j["lines"].append(line.strip())
            m = LINE_RE.search(line)
            if m and m.group(2) in by_id:
                by_id[m.group(2)].update(state="ok", qmetry_key=m.group(3))

        try:
            res = push.commit_story(self.cfg, j["internal_key"], j["code"], True, log=log,
                                    client=self.qmetry_client, jira_exists=self.jira_exists)
            for i in j["items"]:
                if i["state"] == "sending":
                    i["state"] = "ok"
            self._finish(j, "done", result=res)
        except ApiError as e:
            for i in j["items"]:
                if i["state"] == "sending":
                    i.update(state="failed", error=e.message[:200])
            partial = any(i["state"] == "ok" for i in j["items"])
            self._finish(j, "partial" if partial else "failed", e.body()["error"])
        except Exception as e:  # noqa: BLE001
            for i in j["items"]:
                if i["state"] == "sending":
                    i.update(state="failed", error=type(e).__name__)
            self._finish(j, "failed", _error("INTERNAL", f"{type(e).__name__}: {e}"[:400]))

    def shutdown(self):
        self.gen_pool.shutdown(wait=False, cancel_futures=True)
        self.commit_pool.shutdown(wait=False, cancel_futures=True)
