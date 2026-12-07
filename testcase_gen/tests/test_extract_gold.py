import json

from testcase_gen.agent import schemas
from testcase_gen.tests.conftest import PKG

G = PKG / "eval" / "gold"


def load(n):
    return json.loads((G / f"{n}.json").read_text(encoding="utf-8"))


def test_ac_counts():
    acs = load("acs")
    assert {k: len(v) for k, v in acs.items()} == {"AUR-201": 5, "AUR-202": 6, "AUR-203": 9, "AUR-204": 4, "AUR-205": 2}


def test_ui_types_and_page_models():
    ui = load("ui_types")
    for story, lst in ui.items():
        assert 13 <= len(lst) <= 14, story
    for story, pm in load("page_models").items():
        assert schemas.validate("page_model", pm) == [], story
