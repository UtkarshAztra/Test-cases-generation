import importlib
import sys

from testcase_gen.agent import rules
from testcase_gen.tests.conftest import MY_DOCS


def test_constants():
    assert len(rules.UI_TYPES) == 14 and len(rules.FLAGGED_UI_TYPES) == 13
    assert "Usability" not in rules.FLAGGED_UI_TYPES
    assert len(rules.ALLOWED_VERBS) == 16 and len(rules.QMETRY_HEADERS) == 14


def test_banned_words_match_common():
    sys.path.insert(0, str(MY_DOCS / "testcase-gen-agent" / "scripts"))
    try:
        common = importlib.import_module("common")
    finally:
        sys.path.pop(0)
    assert rules.QUALITY_BANNED == common.QUALITY_BANNED


def test_settings():
    s = rules.load_settings()
    assert s["page_labels"] == ["login", "supply-protection"]
    assert "known-defect" in s["run_labels"] and "Supply Protection" in s["modules"]
