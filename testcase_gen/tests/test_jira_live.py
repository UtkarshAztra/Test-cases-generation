"""Live, read-only Jira check (only with TCGEN_LIVE=1 and Jira secrets in .env).

Reads the aurora stories from the configured Jira project with GET requests only."""
import pytest

from testcase_gen.agent import jira_source as js
from testcase_gen.agent import schemas
from testcase_gen.agent.config import load_config
from testcase_gen.tests.conftest import PKG

pytestmark = pytest.mark.live


def test_read_aurora_stories_from_jira():
    cfg = load_config().with_overrides({"input": {"source": "jira"}})
    stories = js.read_jql(cfg, knowledge_root=PKG / "knowledge")
    assert stories, f"no issues matched: {js.default_jql(cfg)}"
    for key, s in stories.items():
        assert schemas.validate("story_input", s) == [], key
        assert s["acceptance_criteria"] and s["page_labels"][0] in ("login", "supply-protection")
