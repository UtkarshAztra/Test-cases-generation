"""UI config block: defaults and overrides."""
from testcase_gen.agent import config as C


def test_ui_defaults():
    cfg = C.load_config()
    assert cfg.ui.push_enabled is True
    assert cfg.ui.host == "127.0.0.1" and cfg.ui.port == 8765
    assert cfg.ui.max_generate_jobs == 2 and cfg.ui.poll_ms == 1000
    assert cfg.ui.jql is None


def test_ui_override_loads():
    cfg = C.load_config(overrides={"ui": {"port": 9000}})
    assert cfg.ui.port == 9000 and cfg.ui.push_enabled is True


def test_ui_subcommand_parses_and_refuses_remote_host(capsys):
    from testcase_gen.run import build_parser, main
    a = build_parser().parse_args(["ui", "--port", "9000"])
    assert a.cmd == "ui" and a.port == 9000 and a.host is None
    assert main(["ui", "--host", "0.0.0.0"]) == 1
    assert "local only" in capsys.readouterr().out
