import json
from types import SimpleNamespace

from agent_dev.events import append_event, redact, summarize_event


def test_only_whitelisted_fields_written(tmp_path):
    event = SimpleNamespace(
        id="event-1", tool_name="terminal", tool_call_id="call-1",
        api_key="secret-value", observation={"Authorization": "Bearer sensitive"},
        environment={"password": "not-for-log"},
    )
    summary = summarize_event(event)
    output = tmp_path / "events.jsonl"
    append_event(output, summary)
    text = output.read_text()
    assert "terminal" in text and "call-1" in text
    for secret in ("secret-value", "sensitive", "not-for-log", "Authorization"):
        assert secret not in text
    assert json.loads(text)["event_type"] == "SimpleNamespace"


def test_redacts_error_tokens():
    text = redact("api_key=abc123 Authorization: Bearer abc.def refresh_token=qwerty")
    assert "abc123" not in text and "abc.def" not in text and "qwerty" not in text


def test_unknown_event_is_not_serialized():
    assert summarize_event({"api_key": "value"}) == {"event_type": "dict"}


def test_summary_length_is_bounded():
    event = SimpleNamespace(tool_name="a" * 10000)
    assert len(json.dumps(summarize_event(event))) <= 1000


def test_unicode_summary_length_is_bounded():
    event = SimpleNamespace(**{name: "学" * 100 for name in (
        "id", "tool_name", "tool_call_id", "action_id")})
    assert len(json.dumps(summarize_event(event))) <= 1000
