"""The real local Postgres for tests: a PgStore in a fresh namespace (test_<random>), removed afterwards.
Tests that use it are skipped when the database is not running (`testcase-gen db up`)."""
import uuid

import pytest

from testcase_gen.agent.config import load_config
from testcase_gen.storage import StorageError, pg_settings


def live_cfg(ns: str, **paths):
    cfg = load_config(overrides={"llm": {"provider": "fake"}, "storage": {"backend": "postgres", "namespace": ns}})
    return cfg.with_paths(**paths) if paths else cfg


def live_store(ns: str | None = None):
    from testcase_gen.storage.pg import PgStore
    ns = ns or f"test_{uuid.uuid4().hex[:10]}"
    cfg = live_cfg(ns)
    try:
        st = PgStore(pg_settings(cfg), ns, cfg)
        st.check()
    except StorageError as e:
        pytest.skip(f"local Postgres not available: {e.message}")
    return st


def drop(st) -> None:
    try:
        st.wipe_namespace()
    finally:
        st.close()
