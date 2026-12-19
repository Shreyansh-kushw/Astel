import asyncio
import json
import subprocess
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from services.tools_handler import handle_tool_calls


def tool_call(name, arguments, call_id="call-1"):
    return SimpleNamespace(
        id=call_id,
        function=SimpleNamespace(name=name, arguments=arguments),
    )


def tool_message(messages):
    return messages[-1]


def execute_tool_calls(messages, calls):
    asyncio.run(handle_tool_calls(messages, calls, lsp_tool=None))


def run_edit(messages, arguments):
    execute_tool_calls(messages, [tool_call("Edit", json.dumps(arguments))])


def run_tool(messages, name, arguments):
    execute_tool_calls(messages, [tool_call(name, json.dumps(arguments))])


@pytest.mark.parametrize(
    ("operation", "expected"),
    [
        ("replace", "new"),
        ("insert_before", "newold"),
        ("insert_after", "oldnew"),
    ],
)
def test_edit_applies_operation_and_returns_one_result(tmp_path, operation, expected):
    file_path = tmp_path / "edit.txt"
    file_path.write_text("old", encoding="utf-8")
    messages = []

    run_edit(
        messages,
        {
            "file_path": str(file_path),
            "old_string": "old",
            "new_string": "new",
            "operation": operation,
        },
    )

    assert file_path.read_text(encoding="utf-8") == expected
    assert len(messages) == 1
    assert tool_message(messages)["content"] == expected


def test_edit_reports_invalid_json():
    messages = []

    execute_tool_calls(messages, [tool_call("Edit", "{")])

    assert tool_message(messages)["content"] == "Error: Failed to parse json arguments"


def test_edit_reports_invalid_arguments():
    messages = []

    run_edit(messages, {"file_path": "file.txt"})

    assert tool_message(messages)["content"] == "Error: Invalid edit arguments."


def test_edit_reports_unsupported_operation(tmp_path):
    file_path = tmp_path / "edit.txt"
    file_path.write_text("old", encoding="utf-8")
    messages = []

    run_edit(
        messages,
        {
            "file_path": str(file_path),
            "old_string": "old",
            "new_string": "new",
            "operation": "append",
        },
    )

    assert tool_message(messages)["content"] == "Error: Unsupported edit operation."


@pytest.mark.parametrize("content", ["missing", "old old"])
def test_edit_reports_missing_or_non_unique_old_string(tmp_path, content):
    file_path = tmp_path / "edit.txt"
    file_path.write_text(content, encoding="utf-8")
    messages = []

    run_edit(
        messages,
        {
            "file_path": str(file_path),
            "old_string": "old",
            "new_string": "new",
            "operation": "replace",
        },
    )

    assert tool_message(messages)["content"] == (
        "Old string not unique or not found in file."
    )


def test_edit_reports_missing_file(tmp_path):
    messages = []

    run_edit(
        messages,
        {
            "file_path": str(tmp_path / "missing.txt"),
            "old_string": "old",
            "new_string": "new",
            "operation": "replace",
        },
    )

    assert tool_message(messages)["content"] == "Error: File not found."


def test_edit_reports_permission_error(tmp_path, monkeypatch):
    file_path = tmp_path / "edit.txt"
    file_path.write_text("old", encoding="utf-8")
    messages = []

    def deny_read(self, *args, **kwargs):
        raise PermissionError

    monkeypatch.setattr(Path, "read_text", deny_read)
    run_edit(
        messages,
        {
            "file_path": str(file_path),
            "old_string": "old",
            "new_string": "new",
            "operation": "replace",
        },
    )

    assert tool_message(messages)["content"] == "Error: File access denied."


def test_edit_reports_file_operation_error(tmp_path, monkeypatch):
    file_path = tmp_path / "edit.txt"
    file_path.write_text("old", encoding="utf-8")
    messages = []

    def fail_write(self, *args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(Path, "write_text", fail_write)
    run_edit(
        messages,
        {
            "file_path": str(file_path),
            "old_string": "old",
            "new_string": "new",
            "operation": "replace",
        },
    )

    assert tool_message(messages)["content"] == (
        "Error: File operation failed: disk full"
    )


def test_read_returns_file_contents_and_logs_tool_activity(tmp_path, capsys):
    file_path = tmp_path / "notes.txt"
    file_path.write_text("hello", encoding="utf-8")
    messages = []

    execute_tool_calls(
        messages, [tool_call("Read", json.dumps({"file_path": str(file_path)}))]
    )

    assert tool_message(messages) == {
        "role": "tool",
        "tool_call_id": "call-1",
        "content": "hello",
    }
    logs = capsys.readouterr().err
    assert "Tool call: Read (call-1)" in logs
    assert '"file_path"' in logs
    assert "Tool result: Read (call-1)\n  hello" in logs


def test_read_reports_missing_file():
    messages = []

    execute_tool_calls(
        messages, [tool_call("Read", json.dumps({"file_path": "/missing/file"}))]
    )

    assert tool_message(messages)["content"] == "Error: File not found."


def test_read_reports_invalid_json():
    messages = []

    execute_tool_calls(messages, [tool_call("Read", "{")])

    assert tool_message(messages)["content"] == "Error: Failed to parse json arguments"


@pytest.mark.parametrize(
    ("tool_name", "arguments", "expected"),
    [
        ("Read", [], "Error: Invalid Read arguments."),
        ("Write", [], "Error: Invalid Write arguments."),
        ("Bash", [], "Error: Invalid Bash arguments."),
        ("Skill", [], "Error: Invalid Skill arguments."),
        ("Read", {}, "Error: Invalid Read arguments."),
        ("Write", {"file_path": "file.txt"}, "Error: Invalid Write arguments."),
        ("Bash", {}, "Error: Invalid Bash arguments."),
        ("Skill", {"name": "/review", "args": []}, "Error: Invalid Skill arguments."),
    ],
)
def test_tools_report_invalid_argument_shapes(tool_name, arguments, expected):
    messages = []

    run_tool(messages, tool_name, arguments)

    assert tool_message(messages)["content"] == expected


@pytest.mark.parametrize("tool_name", ["Bash", "Skill"])
def test_tools_report_invalid_json(tool_name):
    messages = []

    execute_tool_calls(messages, [tool_call(tool_name, "{")])

    assert tool_message(messages)["content"] == "Error: Failed to parse json arguments"


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (PermissionError(), "Error: File read access denied."),
        (OSError("I/O failure"), "Error: File operation failed: I/O failure"),
        (
            UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"),
            "Error: File is not valid UTF-8.",
        ),
    ],
)
def test_read_reports_file_errors(tmp_path, monkeypatch, error, expected):
    file_path = tmp_path / "read.txt"
    file_path.write_text("content", encoding="utf-8")
    messages = []

    def fail_read(self, *args, **kwargs):
        raise error

    monkeypatch.setattr(Path, "read_text", fail_read)
    run_tool(messages, "Read", {"file_path": str(file_path)})

    assert tool_message(messages)["content"] == expected


def test_write_creates_parent_directories_and_returns_content(tmp_path):
    file_path = tmp_path / "nested" / "output.txt"
    messages = []

    execute_tool_calls(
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

    execute_tool_calls(messages, [tool_call("Write", "{")])

    assert tool_message(messages)["content"] == "Error: Failed to parse json arguments"


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (PermissionError(), "Error: File access denied."),
        (OSError("disk full"), "Error: File operation failed: disk full"),
        (
            UnicodeEncodeError("utf-8", "\udcff", 0, 1, "surrogates not allowed"),
            "Error: Content is not valid UTF-8.",
        ),
    ],
)
def test_write_reports_file_errors(tmp_path, monkeypatch, error, expected):
    file_path = tmp_path / "write.txt"
    messages = []

    def fail_write(self, *args, **kwargs):
        raise error

    monkeypatch.setattr(Path, "write_text", fail_write)
    run_tool(
        messages,
        "Write",
        {"file_path": str(file_path), "content": "content"},
    )

    assert tool_message(messages)["content"] == expected


def test_bash_returns_runner_output(monkeypatch):
    monkeypatch.setattr(
        "services.tools_handler.run_bash", lambda command: f"ran:{command}"
    )
    messages = []

    execute_tool_calls(messages, [tool_call("Bash", json.dumps({"command": "pwd"}))])

    assert tool_message(messages)["content"] == "ran:pwd"


def test_bash_reports_timeout(monkeypatch):
    monkeypatch.setattr(
        "services.tools_handler.run_bash",
        lambda command: (_ for _ in ()).throw(
            subprocess.TimeoutExpired(command, timeout=60)
        ),
    )
    messages = []

    run_tool(messages, "Bash", {"command": "long-running command"})

    assert tool_message(messages)["content"] == "Error: Command timed out."


def test_bash_reports_runner_error(monkeypatch):
    def fail_command(command):
        raise RuntimeError("runner failed")

    monkeypatch.setattr("services.tools_handler.run_bash", fail_command)
    messages = []

    run_tool(messages, "Bash", {"command": "pwd"})

    assert tool_message(messages)["content"] == "Error encountered: runner failed"


def test_skill_returns_instructions_to_model(monkeypatch):
    monkeypatch.setattr(
        "services.tools_handler.invoke_skill",
        AsyncMock(side_effect=lambda name, args, lsp_tool=None: f"{name}:{args}"),
    )
    messages = []

    execute_tool_calls(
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
        "services.tools_handler.invoke_skill",
        AsyncMock(side_effect=lambda name, args, lsp_tool=None: f"{name}:{args}"),
    )
    messages = []

    execute_tool_calls(messages, [tool_call("Skill", json.dumps({"name": "/review"}))])

    assert tool_message(messages)["content"] == "/review:None"


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (FileNotFoundError(), "Error: Skill file not found."),
        (PermissionError(), "Error: Skill file access denied."),
        (
            UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"),
            "Error: Skill file is not valid UTF-8.",
        ),
        (OSError("read failure"), "Error: Skill operation failed: read failure"),
        (RuntimeError("loader failed"), "Error encountered: loader failed"),
    ],
)
def test_skill_reports_loader_errors(monkeypatch, error, expected):
    async def fail_skill(name, args, lsp_tool=None):
        raise error

    monkeypatch.setattr("services.tools_handler.invoke_skill", fail_skill)
    messages = []

    run_tool(messages, "Skill", {"name": "/review"})

    assert tool_message(messages)["content"] == expected


def test_unknown_tool_returns_error():
    messages = []

    execute_tool_calls(messages, [tool_call("Unknown", "{}")])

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

    execute_tool_calls(messages, calls)

    assert [message["tool_call_id"] for message in messages] == ["call-1", "call-2"]
    assert [message["content"] for message in messages] == ["first", "second"]
