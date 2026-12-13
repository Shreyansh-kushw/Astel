# Claude Code Agent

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

Install dependencies and run a prompt:

```sh
uv sync
uv run app/main.py -p "List the contents of the current working directory"
```
