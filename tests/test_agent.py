from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import services.agent as agent


def chat_response(message):
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def test_run_agent_sends_request_to_openai_compatible_client(monkeypatch):
    client = Mock()
    expected_response = object()
    client.chat.completions.create.return_value = expected_response
    openai_factory = Mock(return_value=client)
    monkeypatch.setattr(agent, "OpenAI", openai_factory)

    messages = [{"role": "user", "content": "hello"}]
    tool_definitions = [{"type": "function"}]
    result = agent.run_agent(
        "test-model",
        messages,
        tool_definitions,
        "test-key",
        "https://example.invalid/v1",
    )

    assert result is expected_response
    openai_factory.assert_called_once_with(
        api_key="test-key", base_url="https://example.invalid/v1"
    )
    client.chat.completions.create.assert_called_once_with(
        model="test-model", messages=messages, tools=tool_definitions
    )


def test_run_agent_loop_continues_after_tool_call(monkeypatch, capsys):
    tool_calls = [object()]
    responses = iter(
        [
            chat_response(SimpleNamespace(content=None, tool_calls=tool_calls)),
            chat_response(SimpleNamespace(content="Done", tool_calls=None)),
        ]
    )
    run_agent = Mock(side_effect=lambda *args: next(responses))
    handle_calls = Mock(
        side_effect=lambda messages, calls: messages.append({"role": "tool"})
    )
    monkeypatch.setattr(agent, "run_agent", run_agent)
    monkeypatch.setattr("services.tools_handler.handle_tool_calls", handle_calls)
    messages = [{"role": "user", "content": "read a file"}]

    result = agent.run_agent_loop("model", messages, [], 30, "key", "url")

    assert result == "Done"
    assert run_agent.call_count == 2
    handle_calls.assert_called_once_with(messages, tool_calls)
    assert messages[-2] == {"role": "tool"}
    logs = capsys.readouterr().err
    assert "[agent] Iteration 1/30: sending request" in logs
    assert "[agent] Assistant requested 1 tool call(s)" in logs
    assert "[agent] Assistant: Done" in logs


def test_run_agent_loop_rejects_empty_choices(monkeypatch):
    monkeypatch.setattr(agent, "run_agent", lambda *args: SimpleNamespace(choices=[]))

    with pytest.raises(RuntimeError, match="no choices in response"):
        agent.run_agent_loop("model", [], [], 30, "key", "url")


def test_run_agent_loop_stops_at_iteration_limit(monkeypatch):
    response = chat_response(SimpleNamespace(content=None, tool_calls=[object()]))
    run_agent = Mock(return_value=response)
    handle_calls = Mock()
    monkeypatch.setattr(agent, "run_agent", run_agent)
    monkeypatch.setattr("services.tools_handler.handle_tool_calls", handle_calls)

    result = agent.run_agent_loop("model", [], [], 3, "key", "url")

    assert result == "--- Maximum iteration limit reached. ---"
    assert run_agent.call_count == 3
    assert handle_calls.call_count == 3
