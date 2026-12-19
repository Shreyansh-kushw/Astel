import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

import services.agent as agent
from utils.schemas import Messages, ToolCall


def chat_response(message):
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def test_run_agent_sends_request_to_openai_compatible_client(monkeypatch):
    client = Mock()
    client.with_options.return_value = client
    expected_response = object()
    client.chat.completions.create = AsyncMock(return_value=expected_response)
    openai_factory = Mock(return_value=client)
    monkeypatch.setattr(agent, "AsyncOpenAI", openai_factory)

    messages = [{"role": "user", "content": "hello"}]
    tool_definitions = [{"type": "function"}]
    result = asyncio.run(
        agent.run_agent(
            "test-model",
            messages,
            tool_definitions,
            "test-key",
            "https://example.invalid/v1",
        )
    )

    assert result is expected_response
    openai_factory.assert_called_once_with(
        api_key="test-key", base_url="https://example.invalid/v1"
    )
    client.with_options.assert_called_once_with(max_retries=5)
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
    run_agent = AsyncMock(side_effect=lambda *args: next(responses))
    handle_calls = AsyncMock(
        side_effect=lambda messages, calls, lsp_tool: messages.append({"role": "tool"})
    )
    monkeypatch.setattr(agent, "run_agent", run_agent)
    monkeypatch.setattr("services.tools_handler.handle_tool_calls", handle_calls)
    messages = [{"role": "user", "content": "read a file"}]

    result = asyncio.run(
        agent.run_agent_loop("model", messages, [], 30, "key", "url", None)
    )

    assert result == "Done"
    assert run_agent.call_count == 2
    handle_calls.assert_awaited_once_with(messages, tool_calls, None)
    assert messages[-2] == {"role": "tool"}
    logs = capsys.readouterr().err
    assert "[Turn 1/30] Waiting for response..." in logs
    assert "[Agent] Requested 1 tool call(s)." in logs
    assert "Assistant\n  Done" in logs


def test_run_agent_loop_rejects_empty_choices(monkeypatch):
    async def empty_response(*args):
        return SimpleNamespace(choices=[])

    monkeypatch.setattr(agent, "run_agent", empty_response)

    with pytest.raises(RuntimeError, match="no choices in response"):
        asyncio.run(agent.run_agent_loop("model", [], [], 30, "key", "url", None))


def test_run_agent_loop_stops_at_iteration_limit(monkeypatch):
    response = chat_response(SimpleNamespace(content=None, tool_calls=[object()]))
    run_agent = AsyncMock(return_value=response)
    handle_calls = AsyncMock()
    monkeypatch.setattr(agent, "run_agent", run_agent)
    monkeypatch.setattr("services.tools_handler.handle_tool_calls", handle_calls)

    result = asyncio.run(agent.run_agent_loop("model", [], [], 3, "key", "url", None))

    assert result == "--- Maximum iteration limit reached. ---"
    assert run_agent.call_count == 3
    assert handle_calls.await_count == 3


def test_run_agent_serializes_uniform_messages(monkeypatch):
    client = Mock()
    client.with_options.return_value = client
    client.chat.completions.create = AsyncMock(return_value=object())
    monkeypatch.setattr(agent, "AsyncOpenAI", Mock(return_value=client))

    messages = [
        Messages(role="system", content="system prompt"),
        Messages(
            role="assistant",
            content=None,
            tool_calls=True,
            tool=[
                ToolCall(
                    tool_id="call-1",
                    name="Read",
                    arguments='{"file_path":"notes.txt"}',
                )
            ],
        ),
    ]

    asyncio.run(agent.run_agent("model", messages, [], "key", "url"))

    sent_messages = client.chat.completions.create.await_args.kwargs["messages"]
    assert sent_messages == [
        {"role": "system", "content": "system prompt"},
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call-1",
                    "type": "function",
                    "function": {
                        "name": "Read",
                        "arguments": '{"file_path":"notes.txt"}',
                    },
                }
            ],
        },
    ]
