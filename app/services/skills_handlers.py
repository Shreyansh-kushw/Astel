import re
from pathlib import Path

import yaml
from services.agent import run_agent_loop
from utils.config import API_KEY, MODEL, BASE_URL
from utils.tools_config import tools
from utils.helpers import _regex_check, _skill_exists
from utils.schemas import Messages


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


async def invoke_skill(skill: str, arguments: list[str] | None = None, lsp_tool=None):
    """Load a skill and replace its argument placeholders with supplied values."""

    if _skill_exists(skill):
        _, frontmatter, body = (
            Path(f".agent/skills/{skill[1:]}/SKILL.md")
            .read_text(encoding="utf-8")
            .split("---", 2)
        )
        body = body.strip()
        frontmatter = yaml.safe_load(frontmatter)
        metadata = f"Skill: {frontmatter['name']} - (located at: .agent/skills/{skill[1:]})\nPaths in the instructions below are relative to that folder."

        if arguments:
            for i, argument in enumerate(arguments):
                pattern = rf"\${i}(?!\w)"
                body = re.sub(pattern, argument, body)
                body = body.replace(f"$ARGUMENT[{i}]", argument)

            body = body.replace("$ARGUMENTS", " ".join(arguments))
        body = metadata + "\n\n" + _regex_check(body)

        if frontmatter.get("context", "") == "fork":
            messages = [
                Messages(
                    role="user",
                    content=body,
                ),
            ]

            response = await run_agent_loop(
                MODEL, messages, tools, 30, API_KEY, BASE_URL, lsp_tool
            )

            return (
                f"Skill {skill[1:]} ran in a separate context and returned: {response}"
            )

        return body

    else:
        body = "/" + skill
        return body
