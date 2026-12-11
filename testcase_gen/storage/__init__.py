"""Where the agent's data lives: files under paths.out (default) or a local Postgres.

Spec: .claude/specs/Phase1/improvements/postgres-storage/05.postgres-storage.md
`storage.backend` in agent.yaml picks the backend; `testcase-gen --storage ...` overrides it once.
The Postgres password comes from .env through the `secrets` map and is never printed.
"""
from __future__ import annotations

from dataclasses import dataclass, field

BACKENDS = ("files", "postgres")
LOOPBACK = ("127.0.0.1", "::1", "localhost")


class StorageError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class StorageDown(StorageError):
    """The database is not reachable."""

    def __init__(self, message: str = "The database is not running. Start it with `testcase-gen db up`."):
        super().__init__(message)


def _storage(cfg) -> dict:
    to_dict = getattr(cfg, "to_dict", None)   # light stand-ins (tests pass a namespace with out_dir) = files
    return ((to_dict() if to_dict else {}).get("storage")) or {}


def backend(cfg) -> str:
    b = str(_storage(cfg).get("backend") or "files").lower()
    if b not in BACKENDS:
        raise ValueError(f"storage.backend must be 'files' or 'postgres', not {b!r}")
    return b


def namespace(cfg) -> str:
    return str(_storage(cfg).get("namespace") or "main")


@dataclass(frozen=True)
class PgSettings:
    host: str
    port: int
    db: str
    user: str
    password: str = field(repr=False)
    pool_max: int = 5
    connect_timeout_s: int = 5

    def safe_url(self) -> str:
        """Connection address without the password, for messages."""
        return f"postgres://{self.user}@{self.host}:{self.port}/{self.db}"

    def __str__(self) -> str:
        return self.safe_url()

    def conninfo(self, db: str | None = None) -> dict:
        """Keyword arguments for psycopg.connect. Never log this."""
        return {"host": self.host, "port": self.port, "dbname": db or self.db, "user": self.user,
                "password": self.password, "connect_timeout": self.connect_timeout_s}


def pg_settings(cfg) -> PgSettings:
    """Postgres settings: host and limits from agent.yaml; user, database and port from the .env names in
    storage.postgres.env (not secret, so never masked); the password from the secret PG_PASSWORD (masked)."""
    import os

    from testcase_gen.agent import config as C
    pg = _storage(cfg).get("postgres") or {}
    host = str(pg.get("host") or "127.0.0.1")
    if host not in LOOPBACK:
        raise StorageError(f"storage.postgres.host must be a local address ({', '.join(LOOPBACK)}), not {host!r}.")
    if not C._ENV_LOADED:
        C.load_env()
    names = {"user": "TCGEN_PG_USER", "db": "TCGEN_PG_DB", "port": "TCGEN_PG_PORT", **(pg.get("env") or {})}
    vals = {}
    for key, env in names.items():
        vals["PG_" + key.upper()] = os.environ.get(env, "")
        if not vals["PG_" + key.upper()]:
            raise StorageError(f"{env} is not set in .env (needed for storage.backend = postgres).")
    try:
        vals["PG_PASSWORD"] = C.secret("PG_PASSWORD", cfg)
    except C.MissingSecret:
        env = ((cfg.to_dict().get("secrets") or {}).get("PG_PASSWORD")) or "PG_PASSWORD"
        raise StorageError(f"{env} is not set in .env (needed for storage.backend = postgres).") from None
    try:
        port = int(vals["PG_PORT"])
    except ValueError:
        raise StorageError("TCGEN_PG_PORT in .env must be a number.") from None
    return PgSettings(host=host, port=port, db=vals["PG_DB"], user=vals["PG_USER"], password=vals["PG_PASSWORD"],
                      pool_max=int(pg.get("pool_max") or 5), connect_timeout_s=int(pg.get("connect_timeout_s") or 5))


def get_store(cfg, *, out_dir=None):
    """The configured backend. files: a FileStore on paths.out (or `out_dir`) and paths.knowledge.
    postgres: a PgStore in storage.namespace (needs the Postgres driver; see the plan's T2)."""
    if backend(cfg) == "files":
        from .files import FileStore
        return FileStore(out_dir or cfg.out_dir, cfg.knowledge_dir, cfg)
    from .pg import get_pg_store  # noqa: WPS433 - only imported in postgres mode
    return get_pg_store(cfg)
