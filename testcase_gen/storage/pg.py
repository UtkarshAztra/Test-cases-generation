"""PgStore: the agent's data in the local Postgres (spec improvements/postgres-storage/05, plan T4, T8-T10).

Driver: pg8000 (pure Python; the psycopg DLL is blocked by Application Control on this laptop).
One connection per thread (the UI runs jobs in threads; pg8000 connections are not thread-safe).
Statements run in autocommit unless wrapped in `_tx()`. Documents go in and out as JSON text, so key
order and text are kept exactly. Everything saved is masked with redact() first, as the file writers do.
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import threading
from datetime import datetime, timezone
from pathlib import Path

from testcase_gen.agent.trace import new_run_id, redact

from . import PgSettings, StorageDown, StorageError, namespace, pg_settings

MIGRATIONS = Path(__file__).resolve().parent / "migrations"
TRACE_KEEP = ("step", "attempt", "ok", "latency_s", "input_tokens", "output_tokens", "ts", "replayed")
DATA_TABLES = ("runs", "llm_calls", "run_events", "step_outputs", "case_file_versions", "questions", "decisions",
               "id_registry", "knowledge_files", "qmetry_map", "commit_log", "eval_runs", "eval_trials",
               "test_runs", "test_results", "ui_state", "out_files")
_STORES: dict[tuple, "PgStore"] = {}
_STORES_LOCK = threading.Lock()


def _j(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str)


def _masked(obj, indent=None):
    """The object as the file writers would save it: JSON text through redact(), parsed back."""
    return json.loads(redact(json.dumps(obj, ensure_ascii=False, indent=indent, default=str)))


def _load(text):
    return None if text is None else json.loads(text)


def _ts(value) -> str | None:
    """An ISO timestamp for a timestamptz column, or None when the record's value is not one."""
    if not value:
        return None
    try:
        datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return str(value)
    except ValueError:
        return None


def connect(settings: PgSettings, db: str | None = None):
    import pg8000.native as pg
    try:
        return pg.Connection(user=settings.user, password=settings.password, host=settings.host,
                             port=settings.port, database=db or settings.db, timeout=settings.connect_timeout_s)
    except Exception as e:  # noqa: BLE001 - any connect failure: plain message, never the DSN or password
        msg = redact(str(e))
        if "password authentication failed" in msg:
            raise StorageError(f"Postgres refused the login for {settings.safe_url()} (check TCGEN_PG_* in .env).") \
                from None
        if "does not exist" in msg and "database" in msg:
            raise StorageError(f"Database missing at {settings.safe_url()}. Run `testcase-gen db up`.") from None
        raise StorageDown() from None


def split_sql(text: str) -> list[str]:
    body = "\n".join(ln for ln in text.splitlines() if not ln.strip().startswith("--"))
    return [s.strip() for s in body.split(";") if s.strip()]


def migrate(conn) -> list[int]:
    """Apply migrations/NNN_*.sql not applied yet, each in one transaction. Returns the versions applied."""
    conn.run("CREATE TABLE IF NOT EXISTS schema_version (version integer PRIMARY KEY, "
             "applied_at timestamptz NOT NULL DEFAULT now())")
    have = {r[0] for r in conn.run("SELECT version FROM schema_version")}
    done = []
    for p in sorted(MIGRATIONS.glob("[0-9][0-9][0-9]_*.sql")):
        v = int(p.name[:3])
        if v in have:
            continue
        conn.run("BEGIN")
        try:
            for stmt in split_sql(p.read_text(encoding="utf-8")):
                conn.run(stmt)
            conn.run("INSERT INTO schema_version (version) VALUES (:v)", v=v)
            conn.run("COMMIT")
        except Exception:
            conn.run("ROLLBACK")
            raise
        done.append(v)
    return done


def get_pg_store(cfg) -> "PgStore":
    s = pg_settings(cfg)
    key = (s.host, s.port, s.db, s.user, namespace(cfg))
    with _STORES_LOCK:
        if key not in _STORES:
            _STORES[key] = PgStore(s, namespace(cfg), cfg)
        return _STORES[key]


class _Sink:
    """The Trace interface over llm_calls / run_events; each line is committed at once (resume needs it)."""

    def __init__(self, store: "PgStore", run_id: str, story: str):
        self.store, self.run_id, self.story, self.records = store, run_id, story, 0
        store._run("INSERT INTO runs (ns, run_id, kind, story, status) VALUES (:ns, :r, 'generate', :st, 'running') "
                   "ON CONFLICT (ns, run_id) DO NOTHING", r=run_id, st=story)   # a trace always has its run row
        rows = store._run("SELECT COALESCE(MAX(seq), 0) FROM (SELECT seq FROM llm_calls WHERE ns=:ns AND run_id=:r "
                          "UNION ALL SELECT seq FROM run_events WHERE ns=:ns AND run_id=:r) x", r=run_id)
        self._seq = rows[0][0]

    def write(self, record: dict) -> None:
        rec = {"run_id": self.run_id, "ts": datetime.now(timezone.utc).isoformat(), **record}
        self._seq += 1
        self.store.insert_trace_line(self.run_id, self.story, self._seq,
                                     redact(json.dumps(rec, ensure_ascii=False, default=str)))
        self.records += 1

    def close(self) -> None:
        return None


def _insert_trace_line(store: "PgStore", run_id: str, story: str, seq: int, line: str) -> None:
    from testcase_gen.agent.resume import call_key
    r = json.loads(line)
    if r.get("step") == "event":
        store._run("INSERT INTO run_events (ns, run_id, seq, story, ts, event, record) VALUES "
                   "(:ns, :r, :s, :st, CAST(:ts AS timestamptz), :ev, CAST(:rec AS json))",
                   r=run_id, s=seq, st=story, ts=_ts(r.get("ts")), ev=str(r.get("event")), rec=line)
        return
    key = call_key(r.get("step"), r.get("model"), r["messages"]) if "messages" in r else None
    store._run(
        "INSERT INTO llm_calls (ns, run_id, seq, story, ts, step, attempt, model, prompt_hash, call_key, ok, "
        "input_tokens, output_tokens, finish_reason, latency_s, replayed, record) VALUES (:ns, :r, :s, :st, "
        "CAST(:ts AS timestamptz), :step, :att, :model, :ph, :ck, :ok, :it, :ot, :fr, :lat, :rep, CAST(:rec AS json))",
        r=run_id, s=seq, st=story, ts=_ts(r.get("ts")), step=r.get("step"), att=r.get("attempt"), model=r.get("model"),
        ph=r.get("prompt_hash"), ck=key, ok=r.get("ok"), it=r.get("input_tokens"), ot=r.get("output_tokens"),
        fr=r.get("finish_reason"), lat=r.get("latency_s"), rep=bool(r.get("replayed")), rec=line)


class PgStore:
    kind = "postgres"

    def __init__(self, settings: PgSettings, ns: str = "main", cfg=None):
        self.settings, self.ns, self.cfg = settings, ns, cfg
        self._local = threading.local()

    # ------------------------------------------------------------------ connection
    def _conn(self):
        c = getattr(self._local, "conn", None)
        if c is None:
            c = connect(self.settings)
            self._local.conn = c
        return c

    def _run(self, sql: str, **params):
        if ":ns" in sql:
            params.setdefault("ns", self.ns)
        try:
            return self._conn().run(sql, **params)
        except StorageError:
            raise
        except Exception as e:  # noqa: BLE001 - a dropped connection: reconnect once
            import pg8000.exceptions as pe
            if isinstance(e, (pe.InterfaceError, OSError)) and not getattr(self._local, "in_tx", False):
                self._local.conn = None
                return self._conn().run(sql, **params)
            raise

    @contextlib.contextmanager
    def _tx(self):
        if getattr(self._local, "in_tx", False):
            yield
            return
        self._run("BEGIN")
        self._local.in_tx = True
        try:
            yield
            self._run("COMMIT")
        except BaseException:
            with contextlib.suppress(Exception):
                self._run("ROLLBACK")
            raise
        finally:
            self._local.in_tx = False

    def close(self) -> None:
        c = getattr(self._local, "conn", None)
        if c is not None:
            with contextlib.suppress(Exception):
                c.close()
            self._local.conn = None

    def check(self) -> None:
        """Reachable and migrated; raises StorageDown / StorageError with a plain message."""
        rows = self._run("SELECT to_regclass('public.schema_version') IS NOT NULL")
        if not rows[0][0] or not self._run("SELECT 1 FROM schema_version LIMIT 1"):
            raise StorageError("The database has no tables yet. Run `testcase-gen db migrate`.")

    # ------------------------------------------------------------------ runs
    def start_run(self, kind, story, *, run_id=None, meta=None) -> str:
        run_id = run_id or new_run_id()
        meta = dict(meta or {})
        jira = None
        if self.cfg is not None and story:
            jira = ((self.cfg.to_dict().get("jira") or {}).get("key_map") or {}).get(story)
        with self._tx():
            self._run("UPDATE runs SET status='stopped', ended_at=COALESCE(ended_at, now()) "
                      "WHERE ns=:ns AND story=:st AND status='running' AND run_id<>:r", st=story, r=run_id)
            self._run("INSERT INTO runs (ns, run_id, kind, story, jira_key, status, model, meta) VALUES "
                      "(:ns, :r, :k, :st, :jk, 'running', :m, CAST(:meta AS jsonb)) ON CONFLICT (ns, run_id) DO "
                      "UPDATE SET status='running', ended_at=NULL",
                      r=run_id, k=kind, st=story, jk=jira, m=meta.get("model"), meta=_j(meta))
        return run_id

    def finish_run(self, run_id, status, totals=None) -> None:
        self._run(
            "UPDATE runs r SET status=:s, ended_at=now(), llm_calls=x.n, failed_attempts=x.f, input_tokens=x.i, "
            "output_tokens=x.o FROM (SELECT count(*) FILTER (WHERE NOT replayed) n, "
            "count(*) FILTER (WHERE NOT replayed AND ok IS FALSE) f, "
            "COALESCE(sum(input_tokens) FILTER (WHERE NOT replayed), 0) i, "
            "COALESCE(sum(output_tokens) FILTER (WHERE NOT replayed), 0) o "
            "FROM llm_calls WHERE ns=:ns AND run_id=:r) x WHERE r.ns=:ns AND r.run_id=:r", s=status, r=run_id)

    def set_run_info(self, run_id, **cols) -> None:
        """config_hash / knowledge_hash / note, once known."""
        for k in ("config_hash", "knowledge_hash", "note"):
            if cols.get(k) is not None:
                self._run(f"UPDATE runs SET {k}=:v WHERE ns=:ns AND run_id=:r", v=str(cols[k]), r=run_id)

    def runs(self, story=None) -> list[dict]:
        rows = self._run("SELECT run_id, kind, story, status, started_at, ended_at, llm_calls, input_tokens, "
                         "output_tokens FROM runs WHERE ns=:ns AND (CAST(:st AS text) IS NULL OR story=:st) "
                         "ORDER BY started_at DESC", st=story)
        keys = ("run_id", "kind", "story", "status", "started_at", "ended_at", "llm_calls", "input_tokens",
                "output_tokens")
        return [dict(zip(keys, r)) for r in rows]

    # ------------------------------------------------------------------ trace
    def trace(self, run_id, story) -> _Sink:
        return _Sink(self, run_id, story)

    def replay_index(self, story):
        from testcase_gen.agent.resume import ReplayIndex
        rows = self._run("SELECT record::text FROM llm_calls WHERE ns=:ns AND story=:st ORDER BY run_id, seq",
                         st=story)
        return ReplayIndex.from_records(json.loads(r[0]) for r in rows) if rows else None

    def insert_trace_line(self, run_id, story, seq, line) -> None:
        """One masked trace line (the exact JSON text the .jsonl would hold)."""
        _insert_trace_line(self, run_id, story, seq, line)

    def trace_lines(self, story) -> list[tuple[str, int, str]]:
        """(run_id, seq, line) of every trace line of the story, in file order."""
        return [tuple(r) for r in self._run(
            "SELECT run_id, seq, record::text FROM llm_calls WHERE ns=:ns AND story=:st UNION ALL "
            "SELECT run_id, seq, record::text FROM run_events WHERE ns=:ns AND story=:st ORDER BY 1, 2", st=story)]

    def stories(self) -> list[str]:
        rows = self._run("SELECT story FROM case_file_versions WHERE ns=:ns UNION SELECT story FROM runs WHERE ns=:ns "
                         "AND story IS NOT NULL UNION SELECT story FROM commit_log WHERE ns=:ns ORDER BY 1")
        return [r[0] for r in rows]

    def version_docs(self, story) -> list[tuple[int, str, str]]:
        """(version_no, source, doc text) oldest first."""
        return [tuple(r) for r in self._run("SELECT version_no, source, doc::text FROM case_file_versions "
                                            "WHERE ns=:ns AND story=:st ORDER BY version_no", st=story)]

    def trace_runs(self, story) -> list[dict]:
        rows = self._run("SELECT run_id, record::text FROM llm_calls WHERE ns=:ns AND story=:st ORDER BY run_id, seq",
                         st=story)
        by_run: dict[str, list] = {}
        for run_id, text in rows:
            rec = json.loads(text)
            by_run.setdefault(run_id, []).append({k: rec[k] for k in TRACE_KEEP if k in rec})
        return [{"run_id": k, "lines": v} for k, v in sorted(by_run.items(), reverse=True)]

    # ------------------------------------------------------------------ steps
    def save_step(self, run_id, story, name, obj) -> None:
        body = redact(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
        with self._tx():
            self._run("DELETE FROM step_outputs WHERE ns=:ns AND run_id=:r AND name=:n", r=run_id, n=name)
            self._run("INSERT INTO step_outputs (ns, run_id, name, story, body) VALUES (:ns, :r, :n, :st, "
                      "CAST(:b AS json))", r=run_id, n=name, st=story, b=body)

    def load_step(self, story, name):
        rows = self._run("SELECT body::text FROM step_outputs WHERE ns=:ns AND story=:st AND name=:n "
                         "ORDER BY id DESC LIMIT 1", st=story, n=name)
        return json.loads(rows[0][0]) if rows else None

    def load_steps(self, story) -> dict:
        rows = self._run("SELECT DISTINCT ON (name) name, body::text FROM step_outputs WHERE ns=:ns AND story=:st "
                         "ORDER BY name, id DESC", st=story)
        got = {n: json.loads(b) for n, b in rows}
        names = [n for n in ("2-ui-map", "4-cases-written") if n in got]
        names += sorted(n for n in got if n.startswith(("5-review-round-", "5-cases-fixed-round-")))
        return {n: got[n] for n in names}

    # ------------------------------------------------------------------ case files
    def load_case_file(self, story):
        rows = self._run("SELECT doc::text FROM case_file_versions WHERE ns=:ns AND story=:st "
                         "ORDER BY version_no DESC LIMIT 1", st=story)
        return json.loads(rows[0][0]) if rows else None

    def save_case_file(self, story, data, source, *, history=True, run_id=None, saved_at=None) -> str:
        from testcase_gen.ui.store import content_version
        version = content_version(data.get("test_cases") or [])
        doc = json.dumps(data, ensure_ascii=False, indent=2)
        with self._tx():
            rows = self._run("SELECT version_no FROM case_file_versions WHERE ns=:ns AND story=:st "
                             "ORDER BY version_no DESC LIMIT 1 FOR UPDATE", st=story)
            top = rows[0][0] if rows else 0
            if rows and not history:
                self._run("UPDATE case_file_versions SET doc=CAST(:d AS json), content_version=:cv, source=:src, "
                          "saved_at=now(), run_id=COALESCE(:r, run_id) WHERE ns=:ns AND story=:st AND version_no=:v",
                          d=doc, cv=version, src=source, r=run_id, st=story, v=top)
            else:
                self._run("INSERT INTO case_file_versions (ns, story, version_no, content_version, saved_at, source, "
                          "run_id, doc) VALUES (:ns, :st, :v, :cv, COALESCE(CAST(:sa AS timestamptz), now()), :src, :r, "
                          "CAST(:d AS json))", st=story, v=top + 1, cv=version, sa=saved_at, src=source, r=run_id,
                          d=doc)
        return version

    def case_files(self, stories=None) -> list[dict]:
        rows = self._run("SELECT story, doc::text FROM case_files WHERE ns=:ns ORDER BY story")
        want = set(stories) if stories is not None else None
        return [json.loads(d) for s, d in rows if want is None or s in want]

    def history(self, story) -> list[dict]:
        rows = self._run("SELECT doc::text FROM case_file_versions WHERE ns=:ns AND story=:st "
                         "ORDER BY version_no DESC OFFSET 1", st=story)
        return [json.loads(r[0]) for r in rows]

    def versions(self, story) -> list[dict]:
        rows = self._run("SELECT version_no, content_version, source, run_id, saved_at FROM case_file_versions "
                         "WHERE ns=:ns AND story=:st ORDER BY version_no", st=story)
        return [dict(zip(("version_no", "content_version", "source", "run_id", "saved_at"), r)) for r in rows]

    # ------------------------------------------------------------------ rendered reports (review, change lists)
    def save_out_file(self, rel: str, story: str, body: bytes, run_id: str | None = None) -> None:
        self._run("INSERT INTO out_files (ns, rel, story, run_id, body) VALUES (:ns, :rel, :st, :r, :b) "
                  "ON CONFLICT (ns, rel) DO UPDATE SET body=EXCLUDED.body, run_id=EXCLUDED.run_id, saved_at=now()",
                  rel=rel, st=story, r=run_id, b=body)

    def out_file(self, rel: str) -> bytes | None:
        rows = self._run("SELECT body FROM out_files WHERE ns=:ns AND rel=:rel", rel=rel)
        return bytes(rows[0][0]) if rows else None

    def out_files(self) -> list[tuple[str, bytes]]:
        return [(r, bytes(b)) for r, b in self._run("SELECT rel, body FROM out_files WHERE ns=:ns ORDER BY rel")]

    # ------------------------------------------------------------------ UI state
    def ui_state(self, name):
        rows = self._run("SELECT doc::text FROM ui_state WHERE ns=:ns AND name=:n", n=name)
        return json.loads(rows[0][0]) if rows else None

    def delete_ui_state(self, name) -> None:
        self._run("DELETE FROM ui_state WHERE ns=:ns AND name=:n", n=name)

    def import_knowledge(self, kroot) -> None:
        """knowledge/decisions into this namespace: rows plus the exact file bytes (as `db import` does)."""
        d = Path(kroot) / "decisions"
        with self._tx():
            if (d / "questions.json").exists():
                self.save_questions(json.loads((d / "questions.json").read_bytes().decode("utf-8")))
            raw = {f"decisions/{n}": (d / n).read_bytes() for n in ("decisions.json", "decisions.md")
                   if (d / n).exists()}
            ds = json.loads(raw["decisions/decisions.json"].decode("utf-8")) if "decisions/decisions.json" in raw else []
            self.save_decisions(ds, raw_files=raw)
            if (d / "id_registry.json").exists():
                self._run("INSERT INTO id_registry (ns, doc) VALUES (:ns, CAST(:d AS json)) ON CONFLICT (ns) "
                          "DO UPDATE SET doc=EXCLUDED.doc", d=(d / "id_registry.json").read_bytes().decode("utf-8"))

    def save_ui_state(self, name, doc) -> None:
        self._run("INSERT INTO ui_state (ns, name, doc) VALUES (:ns, :n, CAST(:d AS json)) ON CONFLICT (ns, name) "
                  "DO UPDATE SET doc=EXCLUDED.doc, updated_at=now()", n=name, d=_j(doc))

    # ------------------------------------------------------------------ QMetry map, commit log
    def load_map(self, default):
        rows = self._run("SELECT doc::text FROM qmetry_map WHERE ns=:ns")
        return json.loads(rows[0][0]) if rows else default

    def save_map(self, m) -> None:
        self._run("INSERT INTO qmetry_map (ns, doc) VALUES (:ns, CAST(:d AS json)) ON CONFLICT (ns) "
                  "DO UPDATE SET doc=EXCLUDED.doc, updated_at=now()", d=json.dumps(m, ensure_ascii=False, indent=2))

    def audit(self, story, rec) -> None:
        line = redact(json.dumps(rec, ensure_ascii=False))
        r = json.loads(line)
        self._run("INSERT INTO commit_log (ns, story, ts, action, code, result, counts, message, record) VALUES "
                  "(:ns, :st, CAST(:ts AS timestamptz), :a, :c, :res, CAST(:cnt AS jsonb), :msg, CAST(:rec AS json))",
                  st=story, ts=_ts(r.get("ts")), a=r.get("action"), c=r.get("code"), res=r.get("result"),
                  cnt=_j(r["counts"]) if r.get("counts") is not None else None, msg=r.get("message"), rec=line)

    def commit_log(self, story=None) -> list[dict]:
        rows = self._run("SELECT record::text FROM commit_log WHERE ns=:ns AND (CAST(:st AS text) IS NULL OR story=:st) "
                         "ORDER BY id", st=story)
        return [json.loads(r[0]) for r in rows]

    # ------------------------------------------------------------------ questions, decisions, registry
    def questions(self) -> list[dict]:
        return [json.loads(r[0]) for r in self._run("SELECT body::text FROM questions WHERE ns=:ns ORDER BY pos")]

    def _put_file(self, rel: str, text: str) -> None:
        """Rendered file bytes as the file writer writes them (text mode: platform line endings)."""
        self._run("INSERT INTO knowledge_files (ns, rel, body) VALUES (:ns, :rel, :b) ON CONFLICT (ns, rel) "
                  "DO UPDATE SET body=EXCLUDED.body", rel=rel, b=text.replace("\n", os.linesep).encode("utf-8"))

    def save_questions(self, qs) -> None:
        from testcase_gen.agent.human_loop import render_questions_md
        with self._tx():
            self._put_file("decisions/questions.json", json.dumps(qs, indent=2, ensure_ascii=False))
            self._put_file("decisions/questions.md", render_questions_md(qs))
            self._run("DELETE FROM questions WHERE ns=:ns")
            for i, q in enumerate(qs):
                self._run("INSERT INTO questions (ns, id, pos, status, story, body) VALUES (:ns, :id, :p, :s, :st, "
                          "CAST(:b AS json))", id=q["id"], p=i, s=q.get("status"), st=q.get("story"),
                          b=json.dumps(q, ensure_ascii=False))

    def decisions(self) -> list[dict]:
        return [json.loads(r[0]) for r in self._run("SELECT body::text FROM decisions WHERE ns=:ns ORDER BY pos")]

    def save_decisions(self, ds, *, raw_files: dict[str, bytes] | None = None) -> None:
        """Rows plus the exact bytes of decisions.json / .md for knowledge_hash: the files' own bytes when
        imported (`raw_files`), else rendered the way the file writer writes them (platform line endings)."""
        from testcase_gen.agent.human_loop import render_decisions_md
        if raw_files is None:
            nl = os.linesep
            raw_files = {"decisions/decisions.json": json.dumps(ds, indent=2, ensure_ascii=False).replace("\n", nl)
                         .encode("utf-8"),
                         "decisions/decisions.md": render_decisions_md(ds).replace("\n", nl).encode("utf-8")}
        with self._tx():
            self._run("DELETE FROM decisions WHERE ns=:ns")
            for i, d in enumerate(ds):
                self._run("INSERT INTO decisions (ns, id, pos, body) VALUES (:ns, :id, :p, CAST(:b AS json))",
                          id=d["id"], p=i, b=json.dumps(d, ensure_ascii=False))
            for rel, body in raw_files.items():
                self._run("INSERT INTO knowledge_files (ns, rel, body) VALUES (:ns, :rel, :b) ON CONFLICT (ns, rel) "
                          "DO UPDATE SET body=EXCLUDED.body", rel=rel, b=body)

    def registry(self) -> dict:
        rows = self._run("SELECT doc::text FROM id_registry WHERE ns=:ns")
        return json.loads(rows[0][0]) if rows else {}

    def save_registry(self, reg) -> None:
        self._put_file("decisions/id_registry.json", json.dumps(reg, indent=2))
        self._run("INSERT INTO id_registry (ns, doc) VALUES (:ns, CAST(:d AS json)) ON CONFLICT (ns) "
                  "DO UPDATE SET doc=EXCLUDED.doc", d=json.dumps(reg, indent=2))

    def decisions_files(self) -> dict[str, bytes]:
        return {rel: bytes(b) for rel, b in self._run("SELECT rel, body FROM knowledge_files WHERE ns=:ns AND "
                                                      "rel LIKE 'decisions/decisions%'")}

    # ------------------------------------------------------------------ maintenance
    def counts(self) -> dict[str, int]:
        return {t: self._run(f"SELECT count(*) FROM {t} WHERE ns=:ns")[0][0] for t in DATA_TABLES}

    def text_columns(self) -> list[tuple[str, str]]:
        rows = self._run("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema='public' "
                         "AND table_name = ANY(:t) AND data_type IN ('text', 'json', 'jsonb', 'bytea')",
                         t=list(DATA_TABLES))
        return [(t, c) for t, c in rows if c != "ns"]

    def scan_for(self, values: dict[str, str]) -> list[tuple[str, str, str, int]]:
        """(secret name, table, column, rows) for every registered secret value found in plain text.
        The values are only sent as query parameters; they are never printed."""
        hits = []
        for t, c in self.text_columns():
            expr = f"convert_from({c}, 'UTF8')" if c == "body" and t == "knowledge_files" else f"{c}::text"
            for name, val in values.items():
                n = self._run(f"SELECT count(*) FROM {t} WHERE position(:v in {expr}) > 0", v=val)[0][0]
                if n:
                    hits.append((name, t, c, n))
        return hits

    def mark_stale_runs(self, older_than_s: int) -> int:
        rows = self._run("UPDATE runs r SET status='stopped', ended_at=now() WHERE ns=:ns AND status='running' AND "
                         "COALESCE((SELECT max(ts) FROM llm_calls l WHERE l.ns=r.ns AND l.run_id=r.run_id), r.started_at)"
                         " < now() - make_interval(secs => :s) RETURNING run_id", s=older_than_s)
        return len(rows)

    def server_address(self) -> str | None:
        rows = self._run("SELECT host(inet_server_addr())")
        return rows[0][0] if rows else None

    def wipe_namespace(self) -> None:
        """Tests only: remove every row of this namespace."""
        with self._tx():
            for t in reversed(DATA_TABLES):
                self._run(f"DELETE FROM {t} WHERE ns=:ns")


def valid_ident(name: str) -> bool:
    return bool(re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", name))
