from testcase_gen.agent.config import load_config
from testcase_gen.agent.tracking import log_run
from testcase_gen.agent.trace import clear_secrets, register_secret


def test_log_run_local_sqlite_store(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # artifacts default to ./mlruns under the sqlite store
    clear_secrets()
    register_secret("TEST_PASSWORD", "Very$ecretPw")
    art = tmp_path / "review.md"
    art.write_text("password used: Very$ecretPw\n")
    cfg = load_config(overrides={"trace": {"mlflow": True}})
    uri = "sqlite:///" + (tmp_path / "mlflow.db").as_posix()
    rid = log_run(cfg, "t", {"model": "m", "leak": "Very$ecretPw"}, {"cases": 4}, [art], tracking_uri=uri,
                  experiment="tcgen-test")
    import mlflow
    r = mlflow.get_run(rid)
    assert r.data.metrics["cases"] == 4 and r.data.params["leak"] == "[REDACTED:TEST_PASSWORD]"
    files = list(tmp_path.rglob("review.md"))
    files = [f for f in files if f != art]
    assert files and "Very$ecretPw" not in files[0].read_text()
    clear_secrets()


def test_disabled_returns_none():
    assert log_run(load_config(), "t", {}, {}) is None
