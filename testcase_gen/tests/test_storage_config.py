"""Storage switch and Postgres settings (spec improvements/postgres-storage/05, plan T1). No database needed."""
import pytest

from testcase_gen import run
from testcase_gen import storage as ST
from testcase_gen.agent import config as C
from testcase_gen.agent.trace import clear_secrets, redact

FAKE = {"TCGEN_PG_USER": "tcgen", "TCGEN_PG_PASSWORD": "Pw-not-real-7731xq", "TCGEN_PG_DB": "tcgen",
        "TCGEN_PG_PORT": "5433"}


@pytest.fixture
def pg_env(monkeypatch):
    monkeypatch.setattr(C, "_ENV_LOADED", True)
    for k, v in FAKE.items():
        monkeypatch.setenv(k, v)
    yield
    clear_secrets()


def test_default_is_files():
    cfg = C.load_config()
    assert ST.backend(cfg) == "files"
    assert ST.namespace(cfg) == "main"


def test_cli_override():
    args = run.build_parser().parse_args(["--storage", "postgres", "questions"])
    assert ST.backend(run._cfg(args)) == "postgres"
    args = run.build_parser().parse_args(["questions"])
    assert ST.backend(run._cfg(args)) == "files"


def test_bad_backend_raises():
    cfg = C.load_config().with_overrides({"storage": {"backend": "mongo"}})
    with pytest.raises(ValueError):
        ST.backend(cfg)


def test_unknown_storage_key_refused():
    with pytest.raises(C.ConfigError):
        C.load_config(overrides={"storage": {"bogus": 1}})


def test_config_hash_ignores_storage():
    cfg = C.load_config()
    assert C.config_hash(cfg) == C.config_hash(cfg.with_overrides({"storage": {"backend": "postgres"}}))
    assert C.config_hash(cfg) != C.config_hash(cfg.with_overrides({"review": {"max_rounds": 3}}))


def test_config_hash_same_as_before_storage_existed():
    cfg = C.load_config()
    d = cfg.to_dict()
    d.pop("storage")
    assert C.config_hash(cfg) == C.config_hash(C.Config(d))


def test_non_loopback_host_refused(pg_env):
    cfg = C.load_config().with_overrides({"storage": {"postgres": {"host": "10.0.0.5"}}})
    with pytest.raises(ST.StorageError) as e:
        ST.pg_settings(cfg)
    assert "local address" in e.value.message


def test_settings_never_show_password(pg_env):
    s = ST.pg_settings(C.load_config())
    assert (s.host, s.port, s.db, s.user) == ("127.0.0.1", 5433, "tcgen", "tcgen")
    pw = FAKE["TCGEN_PG_PASSWORD"]
    for text in (str(s), repr(s), s.safe_url()):
        assert pw not in text
    assert s.safe_url() == "postgres://tcgen@127.0.0.1:5433/tcgen"
    assert redact(f"x {pw} y") == "x [REDACTED:PG_PASSWORD] y"
    # user, database and port are not secret: masking them would hide "tcgen" / "5433" in every trace
    assert redact("tcgen on 5433") == "tcgen on 5433"


def test_missing_env_names_the_variable_only(pg_env, monkeypatch):
    monkeypatch.delenv("TCGEN_PG_PASSWORD")
    with pytest.raises(ST.StorageError) as e:
        ST.pg_settings(C.load_config())
    assert "TCGEN_PG_PASSWORD" in e.value.message


def test_bad_port(pg_env, monkeypatch):
    monkeypatch.setenv("TCGEN_PG_PORT", "abc")
    with pytest.raises(ST.StorageError):
        ST.pg_settings(C.load_config())
