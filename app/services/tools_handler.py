import json
from json import JSONDecodeError
from pathlib import Path

from services.skills_handlers import invoke_skill
from utils.helpers import run_bash


def handle_tool_calls(messages, tool_calls):
    """Execute model-requested tools and append each result to the chat messages."""
    
    for tool_call in tool_calls:
        name = tool_call.function.name
        arguments = tool_call.function.arguments

        if name == "Read":
            try:

                arguments = json.loads(arguments)   
                with open(arguments["file_path"]) as f:
                    response = f.read()
            
            except FileNotFoundError:
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": "Error: File not found."
                    }
                )
            
            except PermissionError:
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": "Error: File read access denied."
                    }
                )

            except JSONDecodeError:
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": "Error: Failed to parse json arguments"
                    }
                )
            
            except Exception as e:
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": f"Error encountered: {e}"
                    }
                )
            else:
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": response
                    }
                )
            
        elif name == "Write":
            try:
                arguments = json.loads(arguments)
                file_path = Path(arguments["file_path"])
                content = arguments["content"]

                if not file_path.exists():
                    file_path.parent.mkdir(parents=True, exist_ok=True)
                    file_path.touch()
                
                with open(file_path, "wt") as f:
                    f.write(content)

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": content
                    }
                )
            
            except PermissionError:
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": "Error: Permission denied."
                    }
                )

            except JSONDecodeError:
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": "Error: Failed to parse json arguments"
                    }
                )

            except Exception as e:
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": f"Error encountered: {e}",
                    }
                )
        
        elif name == "Bash":

            try:
                arguments = json.loads(arguments)
                command = arguments['command']

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": run_bash(command)
                })

            except JSONDecodeError:
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": "Error: Failed to parse json arguments"
                    }
                )
            
            except Exception as e:
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": f"Error encountered: {e}",
                    }
                )
        
        elif name == "Skill":
                try:
                    arguments = json.loads(arguments)
                    name = arguments['name']
                    args = arguments.get('args')
                    if isinstance(args, str):
                        args = args.split()

                    response = invoke_skill(name, args)
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": response,
                        }
                    )
                
                except JSONDecodeError:
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": "Error: Failed to parse json arguments"
                        }
                    )
                
                except Exception as e:
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": f"Error encountered: {e}",
                        }
                    )

        else:
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": f"Error: Requested tool not found :{name}",
                }
            )