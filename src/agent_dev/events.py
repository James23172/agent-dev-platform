"""Minimal, allowlisted event summaries; never serialize complete SDK events."""

import json
import re
from pathlib import Path


def redact(text: str) -> str:
    text = re.sub(r"eyJ[A-Za-z0-9_.-]+", "[REDACTED]", text)
    text = re.sub(r"sk-[A-Za-z0-9_-]+", "[REDACTED]", text)
    text = re.sub(r"(?i)bearer\s+\S+", "Bearer [REDACTED]", text)
    text = re.sub(
        r'''(?i)((?:api_key|access_token|refresh_token|id_token|password|authorization)'''
        r'''[\s"':=]+)[^\s,}]+''',
        r"\1[REDACTED]", text,
    )
    return text[:1000]


def summarize_event(event: object) -> dict[str, object]:
    summary: dict[str, object] = {"event_type": type(event).__name__}
    for name in ("id", "tool_name", "tool_call_id", "action_id"):
        value = getattr(event, name, None)
        if isinstance(value, str):
            summary[name] = redact(value)[:100]
    observation = getattr(event, "observation", None)
    if observation is not None:
        code = getattr(observation, "exit_code", None)
        if type(code) is int:
            summary["exit_code"] = code
    return summary


def append_event(path: Path, summary: dict[str, object]) -> None:
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(summary, ensure_ascii=True) + "\n")
