import re
from pathlib import Path

import yaml
from utils.helpers import _regex_check, _skill_exists


def parse_skills():
    """Return names and descriptions for valid local skill directories."""

    skillset = []
    skills_dir = Path(".agent/skills")

    if skills_dir.exists():
        for skill in skills_dir.iterdir():
            if skill.is_dir() and Path(skill / "SKILL.md").exists():
                _, frontmatter, _ = (
                    Path(skill / "SKILL.md").read_text(encoding="utf-8").split("---", 2)
                )
                metadata = yaml.safe_load(frontmatter)
                skillset.append(f"\t- {metadata['name']} - {metadata['description']}")

    return skillset


def invoke_skill(skill: str, arguments: list[str] | None = None):
    """Load a skill and replace its argument placeholders with supplied values."""

    if _skill_exists(skill):
        _, frontmatter, body = (
            Path(f".agent/skills/{skill[1:]}/SKILL.md")
            .read_text(encoding="utf-8")
            .split("---", 2)
        )
        body = body.strip()
        metadata = yaml.safe_load(frontmatter)
        metadata = f"Skill: {metadata['name']} - (located at: .agent/skills/{skill[1:]})\nPaths in the instructions below are relative to that folder."

        if arguments:
            for i, argument in enumerate(arguments):
                pattern = rf"\${i}(?!\w)"
                body = re.sub(pattern, argument, body)
                body = body.replace(f"$ARGUMENT[{i}]", argument)

            body = body.replace("$ARGUMENTS", " ".join(arguments))
        body = _regex_check(body)
    else:
        body = "/" + skill

    return metadata + "\n\n" + body
