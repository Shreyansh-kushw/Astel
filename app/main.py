import argparse
import os
import sys
import json
import subprocess
import yaml
import re

from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI
from json import JSONDecodeError

# CodeCrafters sets OPENROUTER_API_KEY and OPENROUTER_BASE_URL when it runs your tests.
# To run your program locally, set OPENROUTER_API_KEY to your own OpenRouter key.

load_dotenv()

API_KEY = os.getenv("OPENROUTER_API_KEY")
BASE_URL = os.getenv("OPENROUTER_BASE_URL", default="https://openrouter.ai/api/v1")

# CodeCrafters sets OPENROUTER_MODEL to anthropic/claude-haiku-4.5 when it runs your tests. Locally, you can set it to any model.
MODEL = os.getenv("OPENROUTER_MODEL", default="meta/muse-ember-1.1:free")

def _skill_exists(skill:str): 

    if Path(f".agent/skills/{skill[1:]}/SKILL.md").exists():
        return True
    
    return False

def regex_check(skill_body:str):

    result = re.sub(r'\$(?:ARGUMENTS?(?:\[\d+\])?|\d+)', "", skill_body)
    return result

def run_bash(command):

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=60,
        )
    
    except subprocess.TimeoutExpired as e:
        response = {
            "exit_code": e.returncode,
            "stdout": e.stdout,
            "stderr": e.stderr
        }

    else:
        response = {
            "exit_code": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr
        }

    return json.dumps(response)

def parse_skills():

    skillset = []
    skills_dir = Path(".agent/skills")

    if skills_dir.exists():
        for skill in skills_dir.iterdir():
            if skill.is_dir() and Path(skill / "SKILL.md").exists():
                _, frontmatter, _ = Path(skill/"SKILL.md").read_text(encoding="utf-8").split("---", 2)
                metadata = yaml.safe_load(frontmatter)
                skillset.append(f"\t- {metadata['name']} - {metadata['description']}")

    return skillset

def invoke_skill(skill:str, arguments: list[str] | None = None):
    
    if _skill_exists(skill):
        _, frontmatter, body = Path(f".agent/skills/{skill[1:]}/SKILL.md").read_text(encoding="utf-8").split("---", 2)
        body = body.strip()
        metadata = yaml.safe_load(frontmatter)
        metadata = f"Skill: {metadata['name']} - (located at: .agent/skills/{skill[1:]})\nPaths in the instructions below are relative to that folder."

        if arguments:
            for i, argument in enumerate(arguments):
                pattern = rf'\${i}(?!\w)'
                body = re.sub(pattern, argument, body)
                body = body.replace(f"$ARGUMENT[{i}]", argument)
            
            body = body.replace("$ARGUMENTS", " ".join(arguments))
        body = regex_check(body)
    else:
        body = "/"+skill
    
    return metadata + "\n\n" + body

def parse_prompt(user_prompt: str):

    _skills = []
    _arguments = []
    _prompt = user_prompt.split()
    
    task_prompt = []
    invoked_skills = []

    messages = [{"role":"system", "content": f"You have access to the following skills:\n {'\n'.join(parse_skills())}.\nIf a skill matches the user's request, call the Skill tool with its name and follow the instructions it returns."}]

    i = 0
    while i < len(_prompt):
        while i < len(_prompt) and _prompt[i].startswith("/") and _skill_exists(_prompt[i]):
            _skills.append(_prompt[i])
            i+=1
        
        while i < len(_prompt) and (not _prompt[i].startswith("/") or not _skill_exists(_prompt[i])):
            _arguments.append(_prompt[i])
            i+=1

        if _skills:
            for skill in _skills:
                invoked_skills.append(invoke_skill(skill, _arguments))
            else:
                task_prompt.append(" ".join(_arguments))
                _arguments = []
                _skills = []
        
        else:
            task_prompt.append(" ".join(_arguments))
            _arguments = []
    else:
        if _skills:
            for skill in _skills:
                invoked_skills.append(invoke_skill(skill))
    
    if invoked_skills:
        messages.append(
            {
                "role":"user",
                "content": f"{'\n\n'.join(invoked_skills)}\n\n{'\n'.join(task_prompt)}"
            }
        )
    
    else:
        messages.append(
            {
                "role":"user",
                "content": f"{'\n'.join(task_prompt)}"
            }
        )
    
    return messages

def main():
    p = argparse.ArgumentParser()
    p.add_argument("-p", required=True)
    args = p.parse_args()

    user_prompt = args.p.strip()
    if not API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not set. CodeCrafters sets it when you run `codecrafters test` or `codecrafters submit`. To run your program directly, set it to your own OpenRouter key.")

    client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

    messages = parse_prompt(user_prompt)

    # You can use print statements as follows for debugging, they'll be visible when running tests.
    print("Logs from your program will appear here!", file=sys.stderr)

    iteration = 1
    max_iter = 30
    print(messages)
    while iteration <= max_iter:
        chat = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools= [
                {
                    "type": "function",
                    "function": {
                        "name": "Read",
                        "description": "Reads and returns the contents of a file.",
                        "parameters": {
                            "type":"object",
                            "properties": {
                                "file_path": {
                                    "type": "string",
                                    "description": "The path of the file to read.",
                                }
                            },
                            "required": ["file_path"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "Write",
                        "description": "Writes content to a file.",
                        "parameters": {
                            "type":"object",
                            "properties": {
                                "file_path": {
                                    "type": "string",
                                    "description": "The path of the file to write to.",
                                },
                                "content": {
                                    "type": "string",
                                    "description": "The content to be written in the file."
                                }
                            },
                            "required": ["file_path", "content"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "Bash",
                        "description": "Executes shell commands.",
                        "parameters": {
                            "type":"object",
                            "properties": {
                                "command": {
                                    "type": "string",
                                    "description": "Shell command to execute."
                                }
                            },
                            "required": ["command"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "Skill",
                        "description": "Load a skill's instructions into the conversation",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "name": { "type": "string", "description": "The name of the skill to use" },
                                "args": { "type": "string", "description": "Optional arguments for the skill" }
                                },
                            "required": ["name"],
                        }
                    }
                },
            ] 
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
    
    else:
        print("--- Maximum iteration limit reached. ---")


if __name__ == "__main__":
    main()
