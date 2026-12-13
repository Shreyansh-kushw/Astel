import argparse
import json
import sys
from json import JSONDecodeError
from pathlib import Path

from openai import OpenAI
from services.prompt_parser import parse_prompt
from services.skills_handlers import invoke_skill
from utils.config import API_KEY, BASE_URL, MODEL
from utils.helpers import run_bash
from utils.tools import tools

def main():
    p = argparse.ArgumentParser()
    p.add_argument("-p", required=True)
    args = p.parse_args()

    user_prompt = args.p.strip()

    if not API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not set. CodeCrafters sets it when you run `codecrafters test` or `codecrafters submit`. To run your program directly, set it to your own OpenRouter key.")

    client = OpenAI(api_key=API_KEY, base_url=BASE_URL)
    messages = parse_prompt(user_prompt)

    print("Logs from your program will appear here!", file=sys.stderr)

    iteration = 1
    max_iter = 30

    while iteration <= max_iter:

        chat = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=tools,
        )

        if not chat.choices or len(chat.choices) == 0:
            raise RuntimeError("no choices in response")

        for index, choice in enumerate(chat.choices):
            messages.append(choice.message)

            if choice.message.tool_calls:
                for tool_call in choice.message.tool_calls:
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
                                args = arguments['args']

                                invoke_skill(name, args)
                            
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

            else:
                print(choice.message.content)
                return
        
        iteration += 1
    
    print("--- Maximum iteration limit reached. ---")


if __name__ == "__main__":
    main()
