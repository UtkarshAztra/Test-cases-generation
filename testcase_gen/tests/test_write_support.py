from testcase_gen.agent.write_cases import assemble_description, assign_ids, jaccard
from testcase_gen.tests.helpers import gold_file
from testcase_gen.tests.writer_fixtures import case


def test_description_matches_gold_layout():
    g = {c["id"]: c for c in gold_file("AUR-204")["test_cases"]}["AUR-204-TC05"]
    lines = dict(line.split(": ", 1) for line in g["description"].splitlines())
    parts = {"goal": lines["Goal"], "preconditions": lines["Preconditions"],
             "assumptions": lines["Assumptions"].split("; "), "notes": lines["Notes"]}
    assert assemble_description("AUR-204-TC05", parts, g["covers"]) == g["description"]


def test_ids_new_story_and_registry():
    reg = {}
    out, removed = assign_ids([case("a", ["AC1"], ["Smoke"]), case("b", ["AC1"], ["Smoke"])], [], reg, "AUR-999")
    assert [c["id"] for c in out] == ["AUR-999-TC01", "AUR-999-TC02"] and removed == [] and reg["AUR-999"] == 2
    reg = {"AUR-201": 30}
    out, _ = assign_ids([case("a", ["AC1"], ["Smoke"])], [], reg, "AUR-201")
    assert out[0]["id"] == "AUR-201-TC31"


def test_ids_stable_across_runs():
    reg = {}
    new = [case(k, ["AC1"], ["Smoke"]) for k in "abcde"]
    first, _ = assign_ids(new, [], reg, "AUR-900")
    second, removed = assign_ids([dict(c) for c in new], first, reg, "AUR-900")
    assert [c["id"] for c in first] == [c["id"] for c in second] and removed == []
    # without outline_key, matching falls back to covers + types + summary similarity
    stripped = [{k: v for k, v in c.items() if k != "outline_key"} for c in new]
    third, _ = assign_ids(stripped, first, reg, "AUR-900")
    assert [c["id"] for c in third] == [c["id"] for c in first]


def test_removed_case_reported():
    reg = {}
    new = [case(k, ["AC1"], ["Smoke"]) for k in "abc"]
    first, _ = assign_ids(new, [], reg, "AUR-901")
    second, removed = assign_ids([new[0], new[2]], first, reg, "AUR-901")
    assert removed == [first[1]["id"]] and [c["id"] for c in second] == [first[0]["id"], first[2]["id"]]
    # a later new case never reuses the removed number
    third, _ = assign_ids([new[0], new[2], case("z", ["AC2"], ["Boundary value"])], second, reg, "AUR-901")
    assert third[-1]["id"] == "AUR-901-TC04"


def test_jaccard():
    assert jaccard("Save an Override", "save an override") == 1.0
