import json
import re
import subprocess
from pathlib import Path


def _skill_exists(skill:str): 

    return bool(Path(f".agent/skills/{skill[1:]}/SKILL.md").exists())

def _regex_check(skill_body:str):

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

