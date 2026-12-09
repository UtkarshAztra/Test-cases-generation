import json
import re

from testcase_gen.agent import schemas
from testcase_gen.tests.conftest import PKG

DEC = PKG / "knowledge" / "decisions"


def test_decisions_migrated():
    ds = json.loads((DEC / "decisions.json").read_text(encoding="utf-8"))
    assert len(ds) == 15
    assert [d["id"] for d in ds] == [f"D-{i:03d}" for i in range(1, 16)]
    for d in ds:
        assert schemas.validate("decision", d) == [], d["id"]
        assert d["legacy_ref"]
    assert ds[11]["cases_affected"]["removed"] == ["AUR-201-TC30"]
    assert "AUR-204-TC17" in ds[14]["cases_affected"]["labelled"]["needs-confirmation"]


def test_registry_and_questions():
    """Shape only: the real files change with every generation (and can be emptied for a fresh start)."""
    reg = json.loads((DEC / "id_registry.json").read_text(encoding="utf-8"))
    assert isinstance(reg, dict)
    for story, top in reg.items():
        assert re.fullmatch(r"[A-Z][A-Z0-9]*-\d+", story), story
        assert isinstance(top, int) and not isinstance(top, bool) and top >= 0, (story, top)
    qs = json.loads((DEC / "questions.json").read_text(encoding="utf-8"))
    assert isinstance(qs, list)
    for q in qs:
        assert schemas.validate("question", q) == [], q.get("id")
    ids = [q["id"] for q in qs]
    assert len(ids) == len(set(ids))
