import json
import sys


MAX_PREVIEW_LENGTH = 1200


def _format_value(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            pass

    if isinstance(value, (dict, list)):
        return json.dumps(value, indent=2, ensure_ascii=False)
    return str(value)


def _print_block(label, value):
    text = _format_value(value)
    if len(text) > MAX_PREVIEW_LENGTH:
        text = f"{text[:MAX_PREVIEW_LENGTH]}... ({len(text)} characters total)"

    print(f"\n{label}", file=sys.stderr)
    for line in text.splitlines() or [""]:
        print(f"  {line}", file=sys.stderr)


def log_iteration(iteration, max_iterations):
    print(
        f"\n[Turn {iteration}/{max_iterations}] Waiting for response...",
        file=sys.stderr,
    )


def log_assistant_message(content):
    if content:
        _print_block("Assistant", content)


def log_tool_call(name, call_id, arguments):
    label = f"Tool call: {name}"
    if call_id:
        label += f" ({call_id})"
    _print_block(label, arguments)


def log_tool_result(name, call_id, result):
    label = f"Tool result: {name}"
    if call_id:
        label += f" ({call_id})"
    _print_block(label, result)


def log_iteration_limit():
    print("\n[Agent] Iteration limit reached.", file=sys.stderr)
