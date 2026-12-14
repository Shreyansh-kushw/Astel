import json

from services.terminal_logger import log_tool_call, log_tool_result


def test_tool_call_logs_pretty_json(capsys):
    log_tool_call("Read", "call-1", json.dumps({"file_path": "notes.txt"}))

    output = capsys.readouterr().err
    assert "Tool call: Read (call-1)" in output
    assert '\n    "file_path": "notes.txt"' in output


def test_tool_result_truncates_long_output(capsys):
    log_tool_result("Read", "call-1", "x" * 1400)

    output = capsys.readouterr().err
    assert "Tool result: Read (call-1)" in output
    assert "... (1400 characters total)" in output
