"""Isolated SDK adapter. Import SDK only inside the bounded worker."""

import json
import logging
import os
import sys
from pathlib import Path

from agent_dev.config import RunConfig
from agent_dev.events import append_event, summarize_event


def build_agent(llm):
    from openhands.sdk import Agent, Tool
    from openhands.sdk.tool import register_tool
    from openhands.tools.file_editor import FileEditorTool
    from openhands.tools.task_tracker import TaskTrackerTool
    from openhands.tools.terminal import TerminalTool

    classes = [FileEditorTool, TerminalTool, TaskTrackerTool]
    for tool in classes:
        register_tool(tool.name, tool)
    return Agent(llm=llm, tools=[Tool(name=tool.name) for tool in classes])


def make_llm(config: RunConfig):
    if config.persistence_dir:
        os.environ["OH_PERSISTENCE_DIR"] = config.persistence_dir
    from openhands.sdk import LLM
    from pydantic import SecretStr

    config.validate()
    if config.auth_mode == "subscription":
        # SDK restores/refreshes existing credentials; never launch a login prompt.
        return LLM.from_persisted({"model": config.model, "auth_type": "subscription",
                                  "subscription_vendor": "openai"})
    return LLM(model=config.model, api_key=SecretStr(os.environ["AGENT_DEV_API_KEY"]))


def run_sdk_task(task_dir: Path, config: RunConfig) -> None:
    llm = make_llm(config)
    from openhands.sdk import Conversation

    conversation = Conversation(
        agent=build_agent(llm), workspace=task_dir / "workspace",
        callbacks=[lambda event: append_event(task_dir / "events.jsonl", summarize_event(event))],
        max_iteration_per_run=config.max_iterations, visualizer=None,
    )
    try:
        conversation.send_message(
            "Repair only cart.py in the current workspace. Read README.md and the existing "
            "tests. Do not modify, add, or remove test files, change imports or configuration, "
            "access credentials, install packages, or work outside this workspace. "
            "All prices are integer cents and discounts integer percentages 0..100. "
            "Reject negative prices/quantities/discounts and discounts above 100. "
            "Round half a cent upward using integer arithmetic, including very large integers. "
            "Run the existing tests with the current Python interpreter and report the outcome. "
            f"Current Python interpreter: {sys.executable}. "
            "The platform independently verifies all 11 tests after you finish."
        )
        conversation.run()
    finally:
        conversation.close()


def main() -> int:
    logging.disable(logging.CRITICAL)
    task_dir = Path(sys.argv[1]).resolve()
    try:
        config = RunConfig(**json.loads((task_dir / "worker-config.json").read_text("utf-8")))
        run_sdk_task(task_dir, config)
        return 0
    except Exception as error:  # noqa: BLE001 -- do not leak SDK exception text or credentials
        append_event(task_dir / "events.jsonl", {"event_type": "WorkerError",
                                                "error_type": type(error).__name__})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
