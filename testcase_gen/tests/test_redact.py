import json

from testcase_gen.agent.trace import Trace, clear_secrets, redact, register_secret


def setup_function():
    clear_secrets()


def test_redact_secret_and_email():
    register_secret("TEST_PASSWORD", "S3cr3t!pass")
    s = redact("pw=S3cr3t!pass mail=a.b@corp.example.com keep TEST_USER $TEST_PASSWORD")
    assert "S3cr3t!pass" not in s and "corp.example.com" not in s
    assert "[REDACTED:TEST_PASSWORD]" in s and "[EMAIL]" in s
    assert "TEST_USER" in s and "$TEST_PASSWORD" in s


def test_trace_file_has_no_secret(tmp_path):
    register_secret("TEST_PASSWORD", 'S3cr3t"pass')
    p = tmp_path / "t.jsonl"
    with Trace("r1", p) as t:
        t.write({"step": "x", "messages": [{"role": "user", "content": 'login with S3cr3t"pass and x@y.org'}]})
    text = p.read_text(encoding="utf-8")
    assert 'S3cr3t' not in text and "x@y.org" not in text
    assert "[REDACTED:TEST_PASSWORD]" in text
    json.loads(text.splitlines()[0])
