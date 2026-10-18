from agent_dev.sdk_adapter import build_agent


def test_real_sdk_objects_without_network():
    from openhands.sdk import LLM

    agent = build_agent(LLM(model="openai/test-model", api_key="dummy-for-construction"))
    assert {tool.name for tool in agent.tools} == {"terminal", "file_editor", "task_tracker"}


def test_conversation_callback_and_close_contract(tmp_path):
    from openhands.sdk import LLM, Conversation

    seen = []
    agent = build_agent(LLM(model="openai/test-model", api_key="dummy-for-construction"))
    conversation = Conversation(agent=agent, workspace=tmp_path, callbacks=[seen.append],
                                max_iteration_per_run=12, visualizer=None)
    try:
        conversation.send_message("Do not run: offline contract check only")
        assert seen
        assert conversation.state.max_iterations == 12
    finally:
        conversation.close()
