from testcase_gen.agent.knowledge import Knowledge, knowledge_hash


def test_page_doc_assumptions():
    k = Knowledge()
    pd = k.page_doc("login")
    ids = [a["id"] for a in pd.assumptions]
    assert "Login A1" in ids and len(ids) == len(set(ids))
    sp = k.page_doc("supply-protection")
    assert "SP A12" in [a["id"] for a in sp.assumptions]
    assert "Fields" in pd.sections


def test_decisions_filter():
    k = Knowledge()
    legacy = {d["legacy_ref"] for d in k.decisions(story="AUR-204")}
    assert {"build.py #5", "build.py #6", "build.py #7"} <= legacy
    assert all("AUR-204" in d["stories"] for d in k.decisions(story="AUR-204"))


def test_pick_examples_deterministic_and_not_gold():
    k = Knowledge()
    a = k.pick_examples("supply-protection", ["Boundary value"], 3)
    b = k.pick_examples("supply-protection", ["Boundary value"], 3)
    assert len(a) == 3 and [x["id"] for x in a] == [x["id"] for x in b]
    assert not any(str(x["id"]).startswith("AUR-20") for x in a)


def test_context_helpers():
    k = Knowledge()
    assert "Email" in k.test_data_for("login")
    assert "App shell" in k.ui_patterns_for(k.page_doc("supply-protection"))
    assert len(knowledge_hash()) == 16
