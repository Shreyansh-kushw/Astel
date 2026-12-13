import re
from pathlib import Path

import yaml
from utils.helpers import _regex_check, _skill_exists


def parse_skills():

    skillset = []
    skills_dir = Path(".agent/skills")

    if skills_dir.exists():
        for skill in skills_dir.iterdir():
            if skill.is_dir() and Path(skill / "SKILL.md").exists():
                _, frontmatter, _ = Path(skill/"SKILL.md").read_text(encoding="utf-8").split("---", 2)
                metadata = yaml.safe_load(frontmatter) or {}
                skillset.append(f"\t- {metadata.get('name', '')} - {metadata.get('description', '')}")

    return skillset

def invoke_skill(skill:str, arguments: list[str] | None = None):
    
    if _skill_exists(skill):
        _, frontmatter, body = Path(f".agent/skills/{skill[1:]}/SKILL.md").read_text(encoding="utf-8").split("---", 2)
        body = body.strip()
        metadata = yaml.safe_load(frontmatter) or {}
        skill_metadata = f"Skill: {metadata.get('name', '')} - (located at: .agent/skills/{skill[1:]})\nPaths in the instructions below are relative to that folder."

        if arguments:
            for i, argument in enumerate(arguments):
                pattern = rf'\${i}(?!\w)'
                body = re.sub(pattern, argument, body)
                body = body.replace(f"$ARGUMENT[{i}]", argument)
            
            body = body.replace("$ARGUMENTS", " ".join(arguments))
        body = _regex_check(body)

        return skill_metadata + "\n\n" + body

    else:
        body = "/" + skill

        return body
    
    
