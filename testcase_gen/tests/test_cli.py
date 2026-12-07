import pytest

from testcase_gen.run import SUBCOMMANDS, build_parser


def test_help_lists_subcommands(capsys):
    with pytest.raises(SystemExit) as e:
        build_parser().parse_args(["--help"])
    assert e.value.code == 0
    out = capsys.readouterr().out
    for c in SUBCOMMANDS:
        assert c in out


def test_generate_requires_target():
    with pytest.raises(SystemExit):
        build_parser().parse_args(["generate"])


def test_parse_test_flags():
    a = build_parser().parse_args(["test", "--story", "AUR-204", "--dry-run", "--include-irreversible"])
    assert a.story == "AUR-204" and a.dry_run and a.include_irreversible and not a.allow_lockout
