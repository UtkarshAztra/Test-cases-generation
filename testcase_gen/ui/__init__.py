"""Local web UI for TestCase-Gen: one screen, stories on the left, the selected story on the right.

Everything here wraps the existing agent code (jira_source, pipeline, qmetry); nothing calls
Jira, QMetry or an LLM directly.
"""
