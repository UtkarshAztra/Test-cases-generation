import os
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
MY_DOCS = REPO / "My_docs"
GOLD_DIR = MY_DOCS / "testcase-gen-agent" / "test-cases"
PKG = REPO / "testcase_gen"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def pytest_collection_modifyitems(config, items):
    if os.environ.get("TCGEN_LIVE") == "1":
        return
    skip = pytest.mark.skip(reason="live test: set TCGEN_LIVE=1")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(autouse=True)
def offline_defaults(request, tmp_path_factory, monkeypatch):
    """Unit tests run offline: the shipped agent.yaml with input.source=file, output.target=disk and
    storage.backend=files (tests never write to the real database; Postgres tests pick their own namespace).

    The shipped defaults (jira / qmetry) are checked in test_shipped_defaults; live tests
    (TCGEN_LIVE=1) use the real file.
    """
    if "live" in request.keywords:
        return
    import yaml
    from testcase_gen.agent import config as C
    data = yaml.safe_load(C.DEFAULT_CONFIG.read_text(encoding="utf-8"))
    data.setdefault("input", {})["source"] = "file"
    data.setdefault("output", {})["target"] = "disk"
    data.setdefault("storage", {})["backend"] = "files"
    p = tmp_path_factory.mktemp("cfg") / "agent.yaml"
    p.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    monkeypatch.setattr(C, "DEFAULT_CONFIG", p)


@pytest.fixture
def repo_root():
    return REPO


@pytest.fixture
def my_docs():
    return MY_DOCS


@pytest.fixture
def gold_dir():
    return GOLD_DIR


@pytest.fixture
def tmp_out(tmp_path):
    d = tmp_path / "out"
    d.mkdir()
    return d
