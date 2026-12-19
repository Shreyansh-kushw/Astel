import json
import subprocess
from json import JSONDecodeError
from pathlib import Path

from services.skills_handlers import invoke_skill
from services.terminal_logger import log_tool_call, log_tool_result
from utils.helpers import run_bash
from utils.schemas import ToolResponse

async def handle_tool_calls(messages, tool_calls, lsp_tool):
    """Execute model-requested tools and append each result to the chat messages."""

    for tool_call in tool_calls:
        name = tool_call.function.name
        arguments = tool_call.function.arguments
        log_tool_call(name, tool_call.id, arguments)

        if name == "Read":
            try:
                arguments = json.loads(arguments)
                if not isinstance(arguments, dict):
                    response = "Error: Invalid Read arguments."
                else:
                    file_path = arguments.get("file_path")
                    if not isinstance(file_path, str) or not file_path:
                        response = "Error: Invalid Read arguments."
                    else:
                        response = Path(file_path).read_text(encoding="utf-8")

            except FileNotFoundError:
                response = "Error: File not found."

            except PermissionError:
                response = "Error: File read access denied."

            except JSONDecodeError:
                response = "Error: Failed to parse json arguments"

            except UnicodeDecodeError:
                response = "Error: File is not valid UTF-8."

            except OSError as e:
                response = f"Error: File operation failed: {e}"

            except Exception as e:
                response = f"Error encountered: {e}"

            messages.append(
                ToolResponse(
                    role="tool",
                    tool_call_id=tool_call.id,
                    content=response
                ),
            )

        elif name == "Write":
            try:
                arguments = json.loads(arguments)
                if not isinstance(arguments, dict):
                    response = "Error: Invalid Write arguments."
                else:
                    file_path = arguments.get("file_path")
                    content = arguments.get("content")
                    if (
                        not isinstance(file_path, str)
                        or not file_path
                        or not isinstance(content, str)
                    ):
                        response = "Error: Invalid Write arguments."
                    else:
                        path = Path(file_path)
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_text(content, encoding="utf-8")
                        response = content

            except FileNotFoundError:
                response = "Error: File not found."

            except PermissionError:
                response = "Error: File access denied."

            except JSONDecodeError:
                response = "Error: Failed to parse json arguments"

            except UnicodeEncodeError:
                response = "Error: Content is not valid UTF-8."

            except OSError as e:
                response = f"Error: File operation failed: {e}"

            except Exception as e:
                response = f"Error encountered: {e}"

            messages.append(
                ToolResponse(
                    role="tool",
                    tool_call_id=tool_call.id,
                    content=response
                ),
            )

        elif name == "Bash":
            try:
                arguments = json.loads(arguments)
                if not isinstance(arguments, dict):
                    response = "Error: Invalid Bash arguments."
                else:
                    command = arguments.get("command")
                    if not isinstance(command, str):
                        response = "Error: Invalid Bash arguments."
                    else:
                        response = run_bash(command)

            except JSONDecodeError:
                response = "Error: Failed to parse json arguments"

            except subprocess.TimeoutExpired:
                response = "Error: Command timed out."

            except Exception as e:
                response = f"Error encountered: {e}"

            messages.append(
                ToolResponse(
                    role="tool",
                    tool_call_id=tool_call.id,
                    content=response
                ),
            )

        elif name == "Skill":
            try:
                arguments = json.loads(arguments)
                if not isinstance(arguments, dict):
                    response = "Error: Invalid Skill arguments."
                else:
                    skill_name = arguments.get("name")
                    args = arguments.get("args")
                    if (
                        not isinstance(skill_name, str)
                        or not skill_name
                        or (args is not None and not isinstance(args, str))
                    ):
                        response = "Error: Invalid Skill arguments."
                    else:
                        if isinstance(args, str):
                            args = args.split()
                        response = await invoke_skill(
                            skill_name, args, lsp_tool=lsp_tool
                        )

            except JSONDecodeError:
                response = "Error: Failed to parse json arguments"

            except FileNotFoundError:
                response = "Error: Skill file not found."

            except PermissionError:
                response = "Error: Skill file access denied."

            except UnicodeDecodeError:
                response = "Error: Skill file is not valid UTF-8."

            except OSError as e:
                response = f"Error: Skill operation failed: {e}"

            except Exception as e:
                response = f"Error encountered: {e}"

            messages.append(
                ToolResponse(
                    role="tool",
                    tool_call_id=tool_call.id,
                    content=response
                ),
            )

        elif name == "Edit":
            try:
                arguments = json.loads(arguments)
                if not isinstance(arguments, dict):
                    response = "Error: Invalid edit arguments."
                else:
                    file_path = arguments.get("file_path")
                    old_string = arguments.get("old_string")
                    new_string = arguments.get("new_string")
                    operation = arguments.get("operation")

                    if (
                        not isinstance(file_path, str)
                        or not file_path
                        or not isinstance(old_string, str)
                        or not old_string
                        or not isinstance(new_string, str)
                    ):
                        response = "Error: Invalid edit arguments."
                    elif operation not in {"replace", "insert_before", "insert_after"}:
                        response = "Error: Unsupported edit operation."
                    else:
                        path = Path(file_path)
                        content = path.read_text(encoding="utf-8")

                        if content.count(old_string) != 1:
                            response = "Old string not unique or not found in file."
                        else:
                            if operation == "replace":
                                updated_content = content.replace(
                                    old_string, new_string, 1
                                )
                            elif operation == "insert_before":
                                updated_content = content.replace(
                                    old_string, new_string + old_string, 1
                                )
                            else:
                                updated_content = content.replace(
                                    old_string, old_string + new_string, 1
                                )

                            path.write_text(updated_content, encoding="utf-8")
                            response = updated_content

            except FileNotFoundError:
                response = "Error: File not found."

            except PermissionError:
                response = "Error: File access denied."

            except JSONDecodeError:
                response = "Error: Failed to parse json arguments"

            except UnicodeDecodeError:
                response = "Error: File is not valid UTF-8."

            except OSError as e:
                response = f"Error: File operation failed: {e}"

            except Exception as e:
                response = f"Error encountered: {e}"

            messages.append(
                ToolResponse(
                    role="tool",
                    tool_call_id=tool_call.id,
                    content=response
                ),
            )

        elif name == "lsp":
            try:
                arguments = json.loads(arguments)
                if not isinstance(arguments, dict):
                    response = "Error: Invalid LSP arguments."
                else:
                    result = await lsp_tool.execute(arguments)
                    response = (
                        result
                        if isinstance(result, str)
                        else json.dumps(result, ensure_ascii=False)
                    )

            except JSONDecodeError:
                response = "Error: Failed to parse json arguments"

            except Exception as e:
                response = f"Error encountered: {e}"

            messages.append(
                ToolResponse(
                    role="tool",
                    tool_call_id=tool_call.id,
                    content=response
                ),
            )

        else:
            messages.append(
                ToolResponse(
                    role="tool",
                    tool_call_id=tool_call.id,
                    content=f"Error: Requested tool not found :{name}",
                ),
            )

