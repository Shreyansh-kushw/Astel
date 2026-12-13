from services.skills_handlers import invoke_skill, parse_skills
from utils.helpers import _skill_exists


def parse_prompt(user_prompt: str):
    """Convert a user prompt and invoked skills into chat messages for the agent."""

    _skills = []
    _arguments = []
    _prompt = user_prompt.split()

    task_prompt = []
    invoked_skills = []

    messages = [
        {
            "role": "system",
            "content": f"You have access to the following skills:\n {'\n'.join(parse_skills())}.\nIf a skill matches the user's request, call the Skill tool with its name and follow the instructions it returns.",
        }
    ]

    i = 0
    while i < len(_prompt):
        while (
            i < len(_prompt)
            and _prompt[i].startswith("/")
            and _skill_exists(_prompt[i])
        ):
            _skills.append(_prompt[i])
            i += 1

        while i < len(_prompt) and (
            not _prompt[i].startswith("/") or not _skill_exists(_prompt[i])
        ):
            _arguments.append(_prompt[i])
            i += 1

        if _skills:
            for skill in _skills:
                invoked_skills.append(invoke_skill(skill, _arguments))
            task_prompt.append(" ".join(_arguments))
            _arguments = []
            _skills = []

        else:
            task_prompt.append(" ".join(_arguments))
            _arguments = []
    if _skills:
        for skill in _skills:
            invoked_skills.append(invoke_skill(skill))

    if invoked_skills:
        messages.append(
            {
                "role": "user",
                "content": f"{'\n\n'.join(invoked_skills)}\n\n{'\n'.join(task_prompt)}",
            }
        )

    else:
        messages.append({"role": "user", "content": f"{'\n'.join(task_prompt)}"})

    return messages
