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

    result = invoke_skill("/review", ["src/app.py", "check imports"])

    assert "Skill: Code Review" in result
    assert "Review src/app.py and check imports. src/app.py check imports" in result


def test_parse_prompt_preserves_plain_prompt(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    messages = parse_prompt("List the project files")

    assert messages[1] == {"role": "user", "content": "List the project files"}
    assert "You have access to the following skills" in messages[0]["content"]
    assert "preserve unrelated or user-authored changes" in messages[0]["content"]
    assert "Line and character positions are 1-based" in messages[0]["content"]


def test_parse_prompt_lists_available_skills(tmp_path, monkeypatch):
    create_skill(tmp_path)
    monkeypatch.chdir(tmp_path)

    messages = parse_prompt("Review this project")

    assert "Code Review - Review source code" in messages[0]["content"]


def test_parse_prompt_invokes_prefixed_skill(tmp_path, monkeypatch):
    create_skill(tmp_path, body="Inspect $0")
    monkeypatch.chdir(tmp_path)

    messages = parse_prompt("/review src/app.py")

    assert messages[1]["role"] == "user"
    assert "Inspect src/app.py" in messages[1]["content"]
    assert "src/app.py" in messages[1]["content"]


def test_parse_prompt_keeps_unknown_slash_command_as_text(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    messages = parse_prompt("/not-a-skill continue")

    assert messages[1]["content"] == "/not-a-skill continue"
