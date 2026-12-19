import asyncio
from unittest.mock import AsyncMock

from services.prompt_parser import parse_prompt
from services.skills_handlers import invoke_skill, parse_skills


def create_skill(tmp_path, name="review", body="Review $0 and $1. $ARGUMENTS"):
    skill_directory = tmp_path / ".agent" / "skills" / name
    skill_directory.mkdir(parents=True)
    (skill_directory / "SKILL.md").write_text(
        f"---\nname: Code Review\ndescription: Review source code\n---\n{body}\n",
        encoding="utf-8",
    )
    return skill_directory


def test_parse_skills_reads_skill_metadata(tmp_path, monkeypatch):
    create_skill(tmp_path)
    monkeypatch.chdir(tmp_path)

    skills = parse_skills()

    assert skills == ["\t- Code Review - Review source code"]


def test_invoke_skill_substitutes_arguments(tmp_path, monkeypatch):
    create_skill(tmp_path)
    monkeypatch.chdir(tmp_path)

    result = asyncio.run(invoke_skill("/review", ["src/app.py", "check imports"]))

    assert "Skill: Code Review" in result
    assert "Review src/app.py and check imports. src/app.py check imports" in result


def test_parse_prompt_preserves_plain_prompt(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    messages = asyncio.run(parse_prompt("List the project files"))

    assert messages[1].model_dump(exclude_none=True) == {
        "role": "user",
        "content": "List the project files",
        "tool_calls": False,
    }
    assert "You have access to the following skills" in messages[0]["content"]
    assert "preserve unrelated or user-authored changes" in messages[0]["content"]
    assert "Line and character positions are 1-based" in messages[0]["content"]


def test_parse_prompt_lists_available_skills(tmp_path, monkeypatch):
    create_skill(tmp_path)
    monkeypatch.chdir(tmp_path)

    messages = asyncio.run(parse_prompt("Review this project"))

    assert "Code Review - Review source code" in messages[0]["content"]


def test_parse_prompt_invokes_prefixed_skill(tmp_path, monkeypatch):
    create_skill(tmp_path, body="Inspect $0")
    monkeypatch.chdir(tmp_path)

    messages = asyncio.run(parse_prompt("/review src/app.py"))

    assert messages[1]["role"] == "user"
    assert "Inspect src/app.py" in messages[1]["content"]
    assert "src/app.py" in messages[1]["content"]


def test_parse_prompt_keeps_unknown_slash_command_as_text(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    messages = asyncio.run(parse_prompt("/not-a-skill continue"))

    assert messages[1]["content"] == "/not-a-skill continue"


def test_forked_skill_awaits_agent_loop_and_passes_lsp_tool(tmp_path, monkeypatch):
    skill_directory = create_skill(tmp_path, body="Do the task")
    skill_file = skill_directory / "SKILL.md"
    skill_file.write_text(
        "---\nname: Code Review\ndescription: Review source code\ncontext: fork\n---\nDo the task\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    run_agent_loop = AsyncMock(return_value="Completed")
    monkeypatch.setattr("services.skills_handlers.run_agent_loop", run_agent_loop)
    lsp_tool = object()

    result = asyncio.run(invoke_skill("/review", lsp_tool=lsp_tool))

    assert result.endswith("returned: Completed")
    run_agent_loop.assert_awaited_once()
    assert run_agent_loop.await_args.args[-1] is lsp_tool
