"""`testcase-gen db ...`: start, stop and look after the local Postgres (spec improvements/postgres-storage/05 §5.4).

up / down / status / shell / backup drive `docker compose` with the repo's .env, so no value is ever on our
command line or in the repo. migrate / check / import / export talk to the database (pg8000).
Every line printed goes through redact().
"""
from __future__ import annotations

import gzip
import json
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from testcase_gen.agent.config import REPO_ROOT, register_all_secrets
from testcase_gen.agent.trace import redact

COMPOSE_FILE = REPO_ROOT / "docker" / "postgres" / "compose.yaml"
ENV_FILE = REPO_ROOT / ".env"
ACTIONS = ("up", "down", "status", "shell", "backup", "migrate", "check", "import", "export")
DOCKER_DEFAULT = Path(r"C:\Program Files\Docker\Docker\resources\bin\docker.exe")
NO_DOCKER = "Docker is not installed or not allowed on this machine. See README -> Postgres storage."


def _p(*a, out=print) -> None:
    out(redact(" ".join(str(x) for x in a)))


_DOCKER = ["docker"]


def compose_cmd(*args: str) -> list[str]:
    return [_DOCKER[0], "compose", "--env-file", str(ENV_FILE), "-f", str(COMPOSE_FILE), *args]


def docker_exe(which=shutil.which) -> str | None:
    """`docker` on PATH, else Docker Desktop's default install folder (a fresh install is not on PATH yet)."""
    found = which("docker")
    if found:
        return found
    return str(DOCKER_DEFAULT) if DOCKER_DEFAULT.exists() and which is shutil.which else None


def _run(args: list[str], *, capture: bool = True, runner=subprocess.run, stdout=None):
    return runner(args, check=False, text=stdout is None, capture_output=capture and stdout is None, stdout=stdout)


def _port(cfg) -> str:
    import os
    env = (((cfg.to_dict().get("storage") or {}).get("postgres") or {}).get("env") or {}).get("port", "TCGEN_PG_PORT")
    return os.environ.get(env) or "5433"


def _healthy(runner) -> bool:
    r = _run(compose_cmd("exec", "-T", "db", "sh", "-c", 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'),
             runner=runner)
    return r.returncode == 0


def run(args, cfg, *, runner=subprocess.run, which=shutil.which, sleep=time.sleep, out=print,
        after_up=None) -> int:
    register_all_secrets(cfg)
    action = args.action
    if action in ("migrate", "check", "import", "export"):
        from . import dbtools
        return dbtools.run(action, args, cfg, out=lambda s: _p(s, out=out))
    exe = docker_exe(which)
    if exe is None:
        _p(NO_DOCKER, out=out)
        return 2
    _DOCKER[0] = exe if which is shutil.which else "docker"
    if which is shutil.which and Path(exe) == DOCKER_DEFAULT:
        import os  # fresh install: its helpers (docker-credential-desktop) are not on PATH until a new login
        os.environ["PATH"] = str(DOCKER_DEFAULT.parent) + os.pathsep + os.environ.get("PATH", "")
    if action == "up":
        r = _run(compose_cmd("up", "-d"), runner=runner)
        if r.returncode != 0:
            _p("docker compose up failed:", (r.stderr or r.stdout or "").strip()[-800:], out=out)
            return 1
        for _ in range(60):
            if _healthy(runner):
                _p(f"Postgres ready on 127.0.0.1:{_port(cfg)}", out=out)
                if after_up is None:
                    from . import dbtools
                    return dbtools.run("migrate", args, cfg, out=lambda s: _p(s, out=out), wait_s=30)
                return after_up(cfg, out)
            sleep(1)
        _p("Postgres did not become ready within 60 s. See `docker compose logs db`.", out=out)
        return 1
    if action == "down":
        r = _run(compose_cmd("stop"), runner=runner)
        _p("Postgres stopped (container and data volume kept)." if r.returncode == 0
           else f"docker compose stop failed: {(r.stderr or '').strip()[-400:]}", out=out)
        return 0 if r.returncode == 0 else 1
    if action == "status":
        r = _run(compose_cmd("ps", "--format", "json"), runner=runner)
        if r.returncode != 0:
            _p("docker compose ps failed:", (r.stderr or "").strip()[-400:], out=out)
            return 1
        rows = []
        for line in (r.stdout or "").splitlines():
            try:
                v = json.loads(line)
            except ValueError:
                continue
            rows.extend(v if isinstance(v, list) else [v])
        if not rows:
            _p("Postgres container is not created. Run `testcase-gen db up`.", out=out)
            return 1
        for v in rows:
            _p(f"{v.get('Name')}: {v.get('State')} {v.get('Health') or ''} {v.get('Publishers') or v.get('Ports') or ''}",
               out=out)
        return 0
    if action == "shell":
        return _run(compose_cmd("exec", "db", "sh", "-c", 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'),
                    capture=False, runner=runner).returncode
    if action == "backup":
        pg = (cfg.to_dict().get("storage") or {}).get("postgres") or {}
        folder = Path(pg.get("backups") or "backups")
        folder = folder if folder.is_absolute() else REPO_ROOT / folder
        folder.mkdir(parents=True, exist_ok=True)
        dest = folder / f"tcgen-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.sql.gz"
        with gzip.open(dest, "wb") as fh:
            r = runner(compose_cmd("exec", "-T", "db", "sh", "-c", 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB"'),
                       check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            fh.write(r.stdout or b"")
        if r.returncode != 0:
            dest.unlink(missing_ok=True)
            _p("pg_dump failed:", (r.stderr or b"").decode("utf-8", "replace").strip()[-400:], out=out)
            return 1
        _p(f"Backup written: {dest}", out=out)
        return 0
    _p(f"unknown db action {action!r}", out=out)
    return 2
