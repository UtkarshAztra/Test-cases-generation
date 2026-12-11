"""`testcase-gen db ...` with docker mocked (plan 05, T3). No Docker needed."""
import subprocess
from types import SimpleNamespace

import pytest
import yaml

from testcase_gen import run
from testcase_gen.agent import config as C
from testcase_gen.agent.trace import clear_secrets
from testcase_gen.storage import cli as DB

PW = "Pw-not-real-9182zz"


@pytest.fixture
def cfg(monkeypatch, tmp_path):
    monkeypatch.setattr(C, "_ENV_LOADED", True)
    for k, v in {"TCGEN_PG_USER": "tcgen", "TCGEN_PG_PASSWORD": PW, "TCGEN_PG_DB": "tcgen",
                 "TCGEN_PG_PORT": "5433"}.items():
        monkeypatch.setenv(k, v)
    yield C.load_config(overrides={"storage": {"postgres": {"backups": str(tmp_path / "bk")}}})
    clear_secrets()


class Runner:
    """Records argv; answers like docker would."""

    def __init__(self, rc=0, stdout="", stderr="", ready_after=0):
        self.calls, self.rc, self.stdout, self.stderr, self.ready_after = [], rc, stdout, stderr, ready_after

    def __call__(self, args, **kw):
        self.calls.append(list(args))
        if "pg_isready" in " ".join(args):
            self.ready_after -= 1
            return SimpleNamespace(returncode=0 if self.ready_after < 0 else 1, stdout="", stderr="")
        if "pg_dump" in " ".join(args):
            return SimpleNamespace(returncode=self.rc, stdout=b"-- dump\n", stderr=b"")
        return SimpleNamespace(returncode=self.rc, stdout=self.stdout, stderr=self.stderr)


def _go(action, cfg, runner, which=lambda _: "docker", out=None):
    lines = []
    rc = DB.run(SimpleNamespace(action=action), cfg, runner=runner, which=which, sleep=lambda _: None,
                out=lines.append, after_up=lambda c, o: 0)
    return rc, lines


def _no_secret(runner, lines):
    for a in runner.calls:
        assert all(PW not in x for x in a)
    assert all(PW not in x for x in lines)


def test_parser_has_db():
    args = run.build_parser().parse_args(["db", "up"])
    assert args.cmd == "db" and args.action == "up"


def test_up_waits_for_ready_then_reports(cfg):
    r = Runner(ready_after=2)
    rc, lines = _go("up", cfg, r)
    assert rc == 0 and lines[-1] == "Postgres ready on 127.0.0.1:5433"
    first = r.calls[0]
    assert first[:3] == ["docker", "compose", "--env-file"] and first[-2:] == ["up", "-d"]
    assert first[3].endswith(".env") and first[5].endswith("compose.yaml")
    assert sum("pg_isready" in " ".join(c) for c in r.calls) == 3
    _no_secret(r, lines)


def test_up_never_ready(cfg):
    rc, lines = _go("up", cfg, Runner(ready_after=999))
    assert rc == 1 and "did not become ready" in lines[-1]


def test_down_keeps_volume(cfg):
    r = Runner()
    rc, lines = _go("down", cfg, r)
    assert rc == 0 and r.calls[0][-1] == "stop" and "volume kept" in lines[0]
    assert not any("-v" in c or "down" in c for c in r.calls)


def test_status(cfg):
    r = Runner(stdout='{"Name": "tcgen-postgres", "State": "running", "Health": "healthy"}\n')
    rc, lines = _go("status", cfg, r)
    assert rc == 0 and "tcgen-postgres: running healthy" in lines[0]
    rc, lines = _go("status", cfg, Runner(stdout=""))
    assert rc == 1 and "not created" in lines[0]


def test_backup_writes_gzip(cfg, tmp_path):
    import gzip
    rc, lines = _go("backup", cfg, Runner())
    assert rc == 0
    files = list((tmp_path / "bk").glob("tcgen-*.sql.gz"))
    assert len(files) == 1 and gzip.open(files[0]).read() == b"-- dump\n"


def test_error_output_is_redacted(cfg):
    rc, lines = _go("up", cfg, Runner(rc=1, stderr=f"auth failed for password {PW}"))
    assert rc == 1 and "[REDACTED:PG_PASSWORD]" in lines[0]
    assert PW not in lines[0]


def test_missing_docker(cfg):
    rc, lines = _go("up", cfg, Runner(), which=lambda _: None)
    assert rc == 2 and "Docker is not installed" in lines[0]


def test_compose_file_is_local_only_with_named_volume():
    d = yaml.safe_load(DB.COMPOSE_FILE.read_text(encoding="utf-8"))
    db = d["services"]["db"]
    assert db["ports"] and all(str(p).startswith("127.0.0.1:") for p in db["ports"])
    assert db["image"].startswith("postgres:16.") and db["volumes"] == ["tcgen_pgdata:/var/lib/postgresql/data"]
    assert "tcgen_pgdata" in d["volumes"]
    text = DB.COMPOSE_FILE.read_text(encoding="utf-8")
    assert "${TCGEN_PG_PASSWORD}" in text and "accuracy" not in text.lower()


def test_ui_refuses_when_database_unusable(monkeypatch, capsys):
    import testcase_gen.storage as ST

    class Down:
        kind = "postgres"

        def check(self):
            raise ST.StorageDown()
    monkeypatch.setattr(ST, "get_store", lambda cfg, **k: Down())
    rc = run.main(["--storage", "postgres", "ui"])
    assert rc == 2 and "not running" in capsys.readouterr().out
