import json
import sys


MAX_PREVIEW_LENGTH = 1200


def _format_value(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            pass

    if isinstance(value, dict):
        return "\n".join(
            f"{key}: {_format_inline(item)}" for key, item in value.items()
        )
    if isinstance(value, list):
        return "\n".join(f"- {_format_inline(item)}" for item in value)
    return str(value)


def _format_inline(value):
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _truncate(text):
    if len(text) > MAX_PREVIEW_LENGTH:
        return f"{text[:MAX_PREVIEW_LENGTH]}... ({len(text)} characters total)"
    return text


def _print_lines(label, value, prefix=""):
    text = _truncate(_format_value(value))
    print(f"\n{label}", file=sys.stderr)
    for line in text.splitlines() or [""]:
        print(f"  {prefix}{line}" if prefix else f"  {line}", file=sys.stderr)


def log_iteration(iteration, max_iterations):
    print(f"\nTurn {iteration}/{max_iterations}", file=sys.stderr)


def log_assistant_message(content):
    if content:
        _print_lines("Assistant", content)


def log_tool_call(name, call_id, arguments):
    _print_lines(name, arguments, prefix="")


def log_tool_result(name, call_id, result):
    text = _truncate(_format_value(result))
    marker = "✗" if text.lower().startswith("error") else "✓"
    first_line, *remaining_lines = text.splitlines() or [""]
    print(f"  {marker} {first_line}".rstrip(), file=sys.stderr)
    for line in remaining_lines:
        print(f"    {line}", file=sys.stderr)


def log_iteration_limit():
    print("\nStopped: maximum iteration limit reached.", file=sys.stderr)


def log_tool_requests(count):
    noun = "tool" if count == 1 else "tools"
    print(f"  Calling {count} {noun}", file=sys.stderr)
