import pytest

from testcase_gen.agent import config as C


def test_defaults_load():
    cfg = C.load_config()
    assert cfg.review.max_rounds == 2
    assert cfg.run.max_wrong_signins == 4
    assert cfg.run.never_click == ["Approve"]
    assert cfg.knowledge_dir.name == "knowledge"


def test_unknown_key_raises(tmp_path):
    p = tmp_path / "c.yaml"
    p.write_text("review: {max_rounds: 2, bogus: 1}\n")
    with pytest.raises(C.ConfigError):
        C.load_config(p)


def test_override_merges(tmp_path):
    p = tmp_path / "c.yaml"
    p.write_text("llm: {provider: fake}\n")
    cfg = C.load_config(p)
    assert cfg.llm.provider == "fake" and cfg.llm.schema_retries == 2


def test_secret_mapping(monkeypatch):
    monkeypatch.setattr(C, "_ENV_LOADED", True)
    monkeypatch.setenv("AURORA_ID", "someone-xyz")
    assert C.secret("TEST_USER") == "someone-xyz"


def test_missing_secret_message_has_no_values(monkeypatch):
    monkeypatch.setattr(C, "_ENV_LOADED", True)
    monkeypatch.delenv("AURORA_PASSWORD", raising=False)
    with pytest.raises(C.MissingSecret) as e:
        C.secret("TEST_PASSWORD")
    assert "TEST_PASSWORD" in str(e.value)


def test_step_model_override():
    cfg = C.load_config()
    assert cfg.step_model("reviewer") != "" and cfg.step_model("writer") == cfg.llm.model
