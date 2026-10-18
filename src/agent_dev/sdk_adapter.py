"""Shared SDK construction; no preset task behavior or credential serialization."""

import os

from agent_dev.config import RunConfig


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
        os.environ['OH_PERSISTENCE_DIR'] = config.persistence_dir
    from openhands.sdk import LLM
    from pydantic import SecretStr

    config.validate()
    if config.auth_mode == 'subscription':
        return LLM.from_persisted({'model': config.model, 'auth_type': 'subscription',
                                  'subscription_vendor': 'openai'})
    return LLM(model=config.model, api_key=SecretStr(os.environ['AGENT_DEV_API_KEY']))
