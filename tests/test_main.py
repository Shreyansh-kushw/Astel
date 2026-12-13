from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import main


def chat_response(message):
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def test_run_agent_sends_request_to_openai_compatible_client(monkeypatch):
    client = Mock()
    expected_response = object()
    client.chat.completions.create.return_value = expected_response
    openai_factory = Mock(return_value=client)
    monkeypatch.setattr(main, "OpenAI", openai_factory)
    monkeypatch.setattr(main, "API_KEY", "test-key")
    monkeypatch.setattr(main, "BASE_URL", "https://example.invalid/v1")

    result = main.run_agent("test-model", [{"role": "user", "content": "hello"}], [])

    assert result is expected_response
    openai_factory.assert_called_once_with(
        api_key="test-key", base_url="https://example.invalid/v1"
    )
    client.chat.completions.create.assert_called_once()


def test_main_requires_api_key(monkeypatch):
    monkeypatch.setattr("sys.argv", ["main.py", "-p", "hello"])
    monkeypatch.setattr(main, "API_KEY", None)

    with pytest.raises(RuntimeError, match="OPENROUTER_API_KEY is not set"):
        main.main()


def test_main_prints_final_assistant_response(monkeypatch, capsys):
    messages = [{"role": "user", "content": "hello"}]
    monkeypatch.setattr("sys.argv", ["main.py", "-p", "  hello  "])
    monkeypatch.setattr(main, "API_KEY", "test-key")
    monkeypatch.setattr(main, "parse_prompt", lambda prompt: messages)
    monkeypatch.setattr(
        main,
        "run_agent",
        lambda model, current_messages, tool_definitions: chat_response(
            SimpleNamespace(content="Hello there", tool_calls=None)
        ),
    )

    main.main()

    captured = capsys.readouterr()
    assert captured.out == "Hello there\n"
    assert "Logs from your program" in captured.err


def test_main_continues_after_tool_call(monkeypatch, capsys):
    messages = [{"role": "user", "content": "read a file"}]
    tool_calls = [object()]
    responses = iter(
        [
            chat_response(SimpleNamespace(content=None, tool_calls=tool_calls)),
            chat_response(SimpleNamespace(content="Done", tool_calls=None)),
        ]
    )
    run_agent = Mock(side_effect=lambda *args: next(responses))
    handle_calls = Mock(
        side_effect=lambda current_messages, calls: current_messages.append(
            {"role": "tool"}
        )
    )
    monkeypatch.setattr("sys.argv", ["main.py", "-p", "read a file"])
    monkeypatch.setattr(main, "API_KEY", "test-key")
    monkeypatch.setattr(main, "parse_prompt", lambda prompt: messages)
    monkeypatch.setattr(main, "run_agent", run_agent)
    monkeypatch.setattr(main, "handle_tool_calls", handle_calls)

    main.main()

    assert run_agent.call_count == 2
    assert handle_calls.call_count == 1
    assert run_agent.call_args_list[1].args[1][-2] == {"role": "tool"}
    assert capsys.readouterr().out == "Done\n"


def test_main_rejects_empty_choices(monkeypatch):
    monkeypatch.setattr("sys.argv", ["main.py", "-p", "hello"])
    monkeypatch.setattr(main, "API_KEY", "test-key")
    monkeypatch.setattr(main, "parse_prompt", lambda prompt: [])
    monkeypatch.setattr(main, "run_agent", lambda *args: SimpleNamespace(choices=[]))

    with pytest.raises(RuntimeError, match="no choices in response"):
        main.main()


def test_main_stops_at_iteration_limit(monkeypatch, capsys):
    repeated_tool_response = chat_response(
        SimpleNamespace(content=None, tool_calls=[object()])
    )
    run_agent = Mock(return_value=repeated_tool_response)
    monkeypatch.setattr("sys.argv", ["main.py", "-p", "keep working"])
    monkeypatch.setattr(main, "API_KEY", "test-key")
    monkeypatch.setattr(main, "parse_prompt", lambda prompt: [])
    monkeypatch.setattr(main, "run_agent", run_agent)
    monkeypatch.setattr(main, "handle_tool_calls", Mock())

    main.main()

    assert run_agent.call_count == 30
    assert "Maximum iteration limit reached" in capsys.readouterr().out
