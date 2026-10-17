"""Command line entry point for the preset SDK task and repeat verification."""

import argparse
import json
import os
from pathlib import Path
from uuid import UUID

from agent_dev.config import RunConfig
from agent_dev.runner import fixture_path, run_task
from agent_dev.tasks import write_json
from agent_dev.verification import snapshot_tests, verify_workspace


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SDK runner: shopping-repair")
    parser.add_argument("--runs-dir", type=Path, default=Path("runs"))
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="repair the preset shopping program")
    run.add_argument("task", choices=["shopping-repair"])
    verify = commands.add_parser("verify", help="repeat verification for an existing task UUID")
    verify.add_argument("run_id")
    args = parser.parse_args(argv)
    if args.command == "run":
        config = RunConfig(model=os.environ.get("AGENT_DEV_MODEL", ""),
                           auth_mode=os.environ.get("AGENT_DEV_AUTH_MODE", "subscription"),
                           persistence_dir=os.environ.get("OH_PERSISTENCE_DIR"))
        record = run_task(args.task, args.runs_dir, config)
        print(json.dumps(record.to_dict(), ensure_ascii=False, indent=2))
        if record.status == "cancelled":
            return 130
        if record.reason == "configuration_error":
            return 2
        return 0 if record.status == "succeeded" else 1
    try:
        task_id = str(UUID(args.run_id))
        if args.run_id != task_id:
            raise ValueError("use the canonical task UUID")
        root = args.runs_dir.resolve()
        task_dir = (root / task_id).resolve()
        if not task_dir.is_relative_to(root):
            raise ValueError("task path escapes run directory")
        task = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
        if task["id"] != task_id or task["task_name"] != "shopping-repair":
            raise ValueError("not a preset task")
        workspace = task_dir / "workspace"
        if workspace.is_symlink() or not workspace.resolve().is_relative_to(task_dir):
            raise ValueError("workspace path escapes task directory")
        unchanged = snapshot_tests(workspace) == snapshot_tests(fixture_path())
        result = verify_workspace(workspace) if unchanged else None
        report = {"fixed_tests_unchanged": unchanged,
                  "verification": result.to_dict() if result else None}
        write_json(task_dir / "reverification.json", report)
        print(json.dumps(report, indent=2))
        if result and result.cancelled:
            return 130
        return 0 if result and result.passed else 1
    except (ValueError, KeyError, OSError):
        print("Cannot verify: invalid or missing preset run.")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
