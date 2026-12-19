# Astel

A command-line coding assistant built in Python. It uses an OpenAI-compatible
chat API and can read and write files, execute shell commands, and load local
agent skills from `.agent/skills/`.

## Requirements

- Python 3.14 or newer
- [uv](https://docs.astral.sh/uv/)
- An API key for an OpenAI-compatible provider (OpenRouter by default)

## Setup

Set `OPENROUTER_API_KEY` in your environment or in a `.env` file at the project
root. Optional settings are `OPENROUTER_BASE_URL` and `OPENROUTER_MODEL`.

Install dependencies, including the test tools, and run a prompt:

```sh
uv sync --group dev
uv run app/main.py -p "List the contents of the current working directory"
```

## Tests

Run the automated suite from the project root:

```sh
uv run pytest
```

To run one test module or get a concise report:

```sh
uv run pytest tests/test_tools_handler.py -q
uv run pytest -q
```

If the pytest command fails to spawn after moving or reusing a virtual environment,
regenerate its launcher with `uv sync --group dev --reinstall-package pytest`.

The automated tests use temporary files and mocked API responses. They do not
need an API key or make network requests.

For a manual end-to-end check, set `OPENROUTER_API_KEY` in your environment or
the project-root `.env` file, then run:

```sh
uv run app/main.py -p "List the contents of the current working directory"
```
