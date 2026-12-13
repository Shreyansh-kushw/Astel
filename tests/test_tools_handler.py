import json
from types import SimpleNamespace

from services.tools_handler import handle_tool_calls


def tool_call(name, arguments, call_id="call-1"):
    return SimpleNamespace(
        id=call_id,
        function=SimpleNamespace(name=name, arguments=arguments),
    )


def tool_message(messages):
    return messages[-1]


def test_read_returns_file_contents(tmp_path):
    file_path = tmp_path / "notes.txt"
    file_path.write_text("hello", encoding="utf-8")
    messages = []

    handle_tool_calls(
        messages, [tool_call("Read", json.dumps({"file_path": str(file_path)}))]
    )

    assert tool_message(messages) == {
        "role": "tool",
        "tool_call_id": "call-1",
        "content": "hello",
    }


def test_read_reports_missing_file():
    messages = []

    handle_tool_calls(
        messages, [tool_call("Read", json.dumps({"file_path": "/missing/file"}))]
    )

    assert tool_message(messages)["content"] == "Error: File not found."


def test_read_reports_invalid_json():
    messages = []

    handle_tool_calls(messages, [tool_call("Read", "{")])

    assert tool_message(messages)["content"] == "Error: Failed to parse json arguments"


def test_write_creates_parent_directories_and_returns_content(tmp_path):
    file_path = tmp_path / "nested" / "output.txt"
    messages = []

    handle_tool_calls(
        messages,
        [
            tool_call(
                "Write", json.dumps({"file_path": str(file_path), "content": "written"})
            )
        ],
    )

    assert file_path.read_text(encoding="utf-8") == "written"
    assert tool_message(messages)["content"] == "written"


def test_write_reports_invalid_json():
    messages = []

    handle_tool_calls(messages, [tool_call("Write", "{")])

    assert tool_message(messages)["content"] == "Error: Failed to parse json arguments"


def test_bash_returns_runner_output(monkeypatch):
    monkeypatch.setattr(
        "services.tools_handler.run_bash", lambda command: f"ran:{command}"
    )
    messages = []

    handle_tool_calls(messages, [tool_call("Bash", json.dumps({"command": "pwd"}))])

    assert tool_message(messages)["content"] == "ran:pwd"


def test_skill_returns_instructions_to_model(monkeypatch):
    monkeypatch.setattr(
        "services.tools_handler.invoke_skill", lambda name, args: f"{name}:{args}"
    )
    messages = []

    handle_tool_calls(
        messages,
        [
            tool_call(
                "Skill", json.dumps({"name": "/review", "args": "src/app.py inspect"})
            )
        ],
    )

    assert tool_message(messages) == {
        "role": "tool",
        "tool_call_id": "call-1",
        "content": "/review:['src/app.py', 'inspect']",
    }


def test_skill_allows_omitted_optional_arguments(monkeypatch):
    monkeypatch.setattr(
        "services.tools_handler.invoke_skill", lambda name, args: f"{name}:{args}"
    )
    messages = []

    handle_tool_calls(messages, [tool_call("Skill", json.dumps({"name": "/review"}))])

    assert tool_message(messages)["content"] == "/review:None"


def test_unknown_tool_returns_error():
    messages = []

    handle_tool_calls(messages, [tool_call("Unknown", "{}")])

    assert (
        tool_message(messages)["content"] == "Error: Requested tool not found :Unknown"
    )


def test_tool_calls_append_one_result_each(monkeypatch):
    monkeypatch.setattr("services.tools_handler.run_bash", lambda command: command)
    messages = []
    calls = [
        tool_call("Bash", json.dumps({"command": "first"}), "call-1"),
        tool_call("Bash", json.dumps({"command": "second"}), "call-2"),
    ]

    handle_tool_calls(messages, calls)

    assert [message["tool_call_id"] for message in messages] == ["call-1", "call-2"]
    assert [message["content"] for message in messages] == ["first", "second"]
