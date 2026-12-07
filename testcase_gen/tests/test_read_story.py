import copy
import json

import pytest

from testcase_gen.agent import read_story as rs
from testcase_gen.agent import schemas
from testcase_gen.tests.conftest import PKG

JIRA = PKG / "knowledge" / "jira" / "aurora-jira-stories-real.json"
KNOW = PKG / "knowledge"
GOLD_ACS = json.loads((PKG / "eval" / "gold" / "acs.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def jira():
    return rs.load_jira(JIRA)


def _issue(jira, key):
    return copy.deepcopy(next(i for i in jira["issues"] if i["key"] == key))


def test_five_stories_valid_with_ac_counts(jira):
    stories = rs.read_all(JIRA, knowledge_root=KNOW)
    assert list(stories) == ["AUR-201", "AUR-202", "AUR-203", "AUR-204", "AUR-205"]
    assert [len(s["acceptance_criteria"]) for s in stories.values()] == [5, 6, 9, 4, 2]
    for k, s in stories.items():
        assert schemas.validate("story_input", s) == []
        assert s["story"]["as_a"] and s["story"]["i_want"] and s["story"]["so_that"]
        for ac in s["acceptance_criteria"]:
            assert "[RI-" in ac["text"], (k, ac["id"])
        assert [a["id"] for a in s["acceptance_criteria"]] == list(GOLD_ACS[k])  # gold texts are short forms


def test_open_question_assumption_and_defect():
    s = rs.read_one(JIRA, "AUR-201", knowledge_root=KNOW)
    assert s["open_questions"][0]["source_assumption"] == "Login A1"
    assert s["open_questions"][2]["source_assumption"] is None
    s4 = rs.read_one(JIRA, "AUR-204", knowledge_root=KNOW)
    assert s4["open_questions"][0]["source_assumption"] == "Supply Protection A12"
    assert s4["open_questions"][0]["possible_defect"] is True
    assert s4["open_questions"][1]["possible_defect"] is False
    assert not s4["open_questions"][0]["text"].startswith("OPEN QUESTION")


def test_field_ids_by_name_not_hardcoded(jira):
    d = copy.deepcopy(jira)
    d["names"]["customfield_99999"] = d["names"].pop("customfield_10100")
    for i in d["issues"]:
        i["fields"]["customfield_99999"] = i["fields"].pop("customfield_10100")
    ids = rs.field_ids(d["names"])
    assert ids["Acceptance Criteria"] == "customfield_99999"
    s = rs.to_story_input(d["issues"][0], ids, knowledge_root=KNOW)
    assert len(s["acceptance_criteria"]) == 5


def test_field_ids_case_insensitive():
    ids = rs.field_ids({"customfield_1": "acceptance criteria", "customfield_2": "OPEN QUESTIONS"})
    assert ids["Acceptance Criteria"] == "customfield_1"
    assert ids["Open Questions"] == "customfield_2"


def test_empty_ac_stops(jira):
    ids = rs.field_ids(jira["names"])
    i = _issue(jira, "AUR-202")
    i["fields"]["customfield_10100"] = ""
    with pytest.raises(rs.InputStop) as e:
        rs.to_story_input(i, ids, knowledge_root=KNOW)
    assert e.value.reason and e.value.question


def test_no_story_sentence_stops(jira):
    ids = rs.field_ids(jira["names"])
    i = _issue(jira, "AUR-202")
    i["fields"]["description"] = "Page: Supply Protection."
    with pytest.raises(rs.InputStop):
        rs.to_story_input(i, ids, knowledge_root=KNOW)


def test_unknown_page_stops_or_warns(jira):
    ids = rs.field_ids(jira["names"])
    i = _issue(jira, "AUR-201")
    i["fields"]["labels"] = ["unknown"]
    with pytest.raises(rs.InputStop) as e:
        rs.to_story_input(i, ids, knowledge_root=KNOW)
    assert "unknown" in e.value.question
    warns: list = []
    s = rs.to_story_input(i, ids, knowledge_root=KNOW, assumptions_only=True, warnings=warns)
    assert s["page_labels"] == ["unknown"] and warns


def test_no_label_stops(jira):
    ids = rs.field_ids(jira["names"])
    i = _issue(jira, "AUR-201")
    i["fields"]["labels"] = []
    with pytest.raises(rs.InputStop):
        rs.to_story_input(i, ids, knowledge_root=KNOW)
