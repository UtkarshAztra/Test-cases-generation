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
