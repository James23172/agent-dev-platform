"""Task records and explicit lifecycle transitions."""

import json
import os
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4


def now() -> str:
    return datetime.now(UTC).isoformat()


def write_json(path: Path, data: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, path)


@dataclass
class TaskRecord:
    id: str
    task_name: str
    status: str
    run_dir: Path
    created_at: str
    updated_at: str
    reason: str | None = None

    def to_dict(self) -> dict:
        data = asdict(self)
        data["run_dir"] = str(self.run_dir)
        return data


def create_task(run_root: Path, task_name: str) -> TaskRecord:
    task_id = str(uuid4())
    run_dir = run_root.resolve() / task_id
    run_dir.mkdir(parents=True, exist_ok=False)
    stamp = now()
    record = TaskRecord(task_id, task_name, "created", run_dir, stamp, stamp)
    save_task(record)
    return record


def save_task(record: TaskRecord) -> None:
    write_json(record.run_dir / "task.json", record.to_dict())


def transition(record: TaskRecord, status: str, reason: str | None = None) -> None:
    allowed = {
        "created": {"running", "failed", "cancelled"},
        "running": {"verifying", "failed", "timed_out", "cancelled"},
        "verifying": {"succeeded", "failed", "timed_out", "cancelled", "needs_review"},
    }
    if status not in allowed.get(record.status, set()):
        raise ValueError(f"invalid transition: {record.status} -> {status}")
    record.status, record.reason, record.updated_at = status, reason, now()
    save_task(record)
