import json
import subprocess

from utils.helpers import _regex_check, _skill_exists, run_bash


def test_skill_exists_for_skill_file(tmp_path, monkeypatch):
    skill_file = tmp_path / ".agent" / "skills" / "review" / "SKILL.md"
    skill_file.parent.mkdir(parents=True)
    skill_file.write_text("instructions", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    assert _skill_exists("/review")
    assert not _skill_exists("/missing")


def test_regex_check_removes_unresolved_placeholders():
    assert _regex_check("$0 $1 $ARGUMENT $ARGUMENTS $ARGUMENT[2]") == "    "


def test_run_bash_returns_exit_code_and_output():
    result = json.loads(run_bash("printf 'hello'"))

    assert result == {"exit_code": 0, "stdout": "hello", "stderr": ""}


def test_run_bash_preserves_nonzero_exit_code():
    result = json.loads(run_bash("printf 'failed'; exit 7"))

    assert result == {"exit_code": 7, "stdout": "failed", "stderr": ""}


def test_run_bash_serializes_timeout(monkeypatch):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(
            args[0], kwargs["timeout"], output="partial", stderr="waiting"
        )

    monkeypatch.setattr("utils.helpers.subprocess.run", timeout)

    result = json.loads(run_bash("long-running-command"))

    assert result["exit_code"] == 124
    assert result["stdout"] == "partial"
    assert result["stderr"] == "waiting"
