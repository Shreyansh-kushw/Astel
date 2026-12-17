# Architecture

This document describes the architecture of the **Claude Code Agent**, a command-line
coding assistant built in Python. It uses an OpenAI-compatible chat API with function
calling (tools) and can read and write files, execute shell commands, navigate code via
the Language Server Protocol (LSP), and load local agent skills.

---

## 1. Project Overview

The agent follows an iterative, tool-using orchestration loop (ReAct-style):

1. The user provides a prompt (optionally targeting a workspace directory).
2. The prompt is parsed into system + user chat messages. Local slash-command skills
   (`/skill`) are detected and their instructions are injected into the user message.
3. The agent calls an OpenAI-compatible chat-completion endpoint with a fixed set of
   tool definitions.
4. If the model requests tool calls, each tool is executed, its result is appended to
   the conversation, and the loop repeats — up to a configurable iteration limit
   (default 30).
5. When the model returns a plain text message (no tool calls), that text is the final
   answer.

Logs (turns, tool calls, results, errors) are written to **stderr** so that **stdout**
remains available for the final assistant response.

---

## 2. Directory Layout

```
.
├── app/
│   ├── main.py              # CLI entry point
│   ├── services/
│   │   ├── agent.py         # Agent loop orchestration
│   │   ├── tools_handler.py # Tool execution (Read/Write/Edit/Bash/Skill/lsp)
│   │   ├── prompt_parser.py # Prompt + skill parsing into chat messages
│   │   ├── skills_handlers.py # Local skill discovery and invocation
│   │   ├── terminal_logger.py # Structured logging to stderr
│   │   └── lsp/
│   │       ├── lsp.py       # LSPTool — agent-facing LSP tool wrapper
│   │       ├── manager.py   # LSPManager — pyright-langserver process lifecycle
│   │       ├── client.py    # LSPClient — JSON-RPC client + document sync
│   │       └── transport.py # JSONRPCTransport — low-level JSON-RPC 2.0 over stdio
│   └── utils/
│       ├── config.py        # Environment configuration (API key, base URL, model)
│       ├── tools_config.py  # OpenAI tool function definitions
│       └── helpers.py       # Subprocess runner, skill path helpers
├── .agent/skills/           # Local slash-command skills (SKILL.md + optional scripts)
├── tests/                   # pytest suite (mocked API, no network required)
├── pyproject.toml           # Project metadata, dependencies, ruff config
├── uv.lock                  # Locked dependency tree
├── README.md                # User-facing setup and usage
├── WHITEBOARD.md            # Project roadmap and resume positioning
└── .github/workflows/ci.yml # GitHub Actions CI (format, lint, tests)
```

---

## 3. Component Overview

### 3.1 Entry Point — `app/main.py`

Parses command-line arguments (`-p` for the prompt, `-d` for the workspace directory),
validates that `OPENROUTER_API_KEY` is configured, instantiates the LSP manager and
LSP tool, parses the prompt into initial messages, and runs the asynchronous agent
loop. On completion it shuts down all LSP clients via `LSPManager.close_all()`.

Responsibilities:
- CLI argument handling
- Workspace directory resolution
- LSP manager/tool construction and teardown
- Kicking off `run_agent_loop()`
- Printing the final assistant response to stdout

### 3.2 Agent Orchestration — `app/services/agent.py`

Contains two async functions:

- **`run_agent(model, messages, tools, API_KEY, BASE_URL)`** — Sends a single
  chat-completion request to the OpenAI-compatible provider using the official
  `openai` Python client. Returns the raw provider response.

- **`run_agent_loop(model, messages, tools, max_iterations, API_KEY, BASE_URL, lsp_tool)`** —
  The core iterative loop. On each iteration it:
  1. Logs the turn number to stderr.
  2. Calls `run_agent()`.
  3. Appends the assistant's message to the conversation history.
  4. If the message contains tool calls, delegates execution to
     `handle_tool_calls()` and continues the loop.
  5. If the message contains plain text, returns it as the final answer.
  6. Stops when the iteration limit is exceeded and returns a limit message.

### 3.3 Tool Execution — `app/services/tools_handler.py`

`handle_tool_calls(messages, tool_calls, lsp_tool)` executes every tool the model
requests and appends a `{"role": "tool", ...}` message for each result. Supported
tools (defined in `app/utils/tools_config.py`):

| Tool | Purpose |
|------|---------|
| `Read` | Reads and returns the UTF-8 contents of a file. |
| `Write` | Creates or overwrites a file (creates parent directories as needed). |
| `Edit` | Exact-string replace / insert-before / insert-after edits in a file. Requires `old_string` to appear exactly once. |
| `Bash` | Executes a shell command on the host with a 60-second timeout; returns JSON `{exit_code, stdout, stderr}`. |
| `Skill` | Loads and invokes a local skill from `.agent/skills/`. |
| `lsp` | Runs a Pyright LSP operation (definition, references, hover, document_symbols) on a Python file. |

Each tool validates its JSON arguments, catches expected errors (missing file,
permission denied, invalid JSON, encoding errors, OS errors), and returns a
structured error string rather than raising. Tool calls and results are logged to
stderr via `terminal_logger`.

### 3.4 Prompt Parsing — `app/services/prompt_parser.py`

`parse_prompt(user_prompt)` builds the initial chat messages:

1. Loads the `SYSTEM_PROMPT`, formatting in the list of available local skills
   (discovered via `skills_handlers.parse_skills()`).
2. Tokenizes the user prompt on whitespace.
3. Detects slash-command skills (tokens starting with `/` that map to an existing
   `.agent/skills/<name>/SKILL.md`). Arguments following a skill token are grouped
   with that skill.
4. Invokes each detected skill (via `invoke_skill`) and injects the skill body into
   the user message, followed by the task prompt.

The result is a list of messages: `[system, user]` ready to send to the model.

### 3.5 Skills — `app/services/skills_handlers.py`

Local skills live in `.agent/skills/<name>/` and consist of a `SKILL.md` file with
YAML frontmatter (`name`, `description`, optional `context`) and an instruction body.

- **`parse_skills()`** — Scans `.agent/skills/` for directories containing a
  `SKILL.md`; parses the frontmatter with PyYAML and returns a formatted list of
  `name - description` entries for the system prompt.
- **`invoke_skill(skill, arguments)`** — Reads the skill's `SKILL.md`, performs
  argument substitution:
  - `$0`, `$ARGUMENT[0]`, `$ARGUMENT[1]`, … → individual positional arguments
  - `$ARGUMENTS` → all arguments joined by spaces
  - Unresolved placeholders are stripped via `_regex_check()`.
  
  If the skill frontmatter has `context: fork`, the skill body is run as a separate
  agent-loop invocation (a subagent) with its own model call; otherwise the skill
  body is returned as text to be injected into the current conversation.

### 3.6 Terminal Logging — `app/services/terminal_logger.py`

All diagnostic output goes to stderr so stdout stays clean for the final response:

- `log_iteration(iteration, max_iterations)` — turn header.
- `log_assistant_message(content)` — assistant text.
- `log_tool_call(name, call_id, arguments)` / `log_tool_result(name, call_id, result)` —
  tool invocation and result blocks (pretty-printed JSON for dicts/lists, truncated
  at 1,200 characters).
- `log_iteration_limit()` — emitted when the max-turn cap is hit.

### 3.7 Configuration — `app/utils/config.py`

Loads environment variables via `python-dotenv` (from a `.env` file at the project
root or the environment):

- `OPENROUTER_API_KEY` — required; no default.
- `OPENROUTER_BASE_URL` — defaults to `https://openrouter.ai/api/v1`.
- `OPENROUTER_MODEL` — defaults to `nvidia/nemotron-3.5-super-vl:free`.

### 3.8 Tool Definitions — `app/utils/tools_config.py`

Exports `tools`, a list of OpenAI function-calling tool schemas (JSON Schema
parameters with `type`, `description`, `properties`, `required`). These are passed
verbatim to the chat-completion API so the model can request tool invocations.

### 3.9 Helpers — `app/utils/helpers.py`

- `run_bash(command)` — Runs a shell command with `subprocess.run`, a 60-second
  timeout, and captures stdout/stderr. Returns a JSON string
  `{"exit_code", "stdout", "stderr"}`; on timeout returns exit code 124.
- `_skill_exists(skill)` — Checks whether `.agent/skills/<name>/SKILL.md` exists.
- `_regex_check(skill_body)` — Strips unresolved `$0`, `$ARGUMENTS`, `$ARGUMENT[n]`
  placeholders from a skill body.

---

## 4. LSP (Language Server Protocol) Stack

The LSP integration lives in `app/services/lsp/` and provides code-intelligence
capabilities (definition, references, hover, document symbols) for Python files via
the Pyright language server.

### 4.1 JSONRPCTransport — `transport.py`

Low-level JSON-RPC 2.0 client over a subprocess's stdio. Implements the LSP framing
protocol (`Content-Length: <n>\r\n\r\n` headers followed by the JSON body):

- `request(method, params, timeout)` — Sends a request, registers an `asyncio.Future`,
  and resolves it when the matching response arrives. Server-initiated requests
  (e.g. `workspace/configuration`) are answered automatically; notifications are
  queued.
- `notify(method, params)` — Sends a fire-and-forget notification.
- `_read_loop()` — Reads messages from stdout, routes responses to pending futures,
  queues notifications, and fails all pending futures on reader errors.
- `close()` — Cancels the reader task.

### 4.2 LSPClient — `client.py`

Wraps `JSONRPCTransport` and implements the LSP client lifecycle:

- `initialize()` — Sends `initialize` with workspace root URI, client info
  (`astel-agent` 0.1.0), and capabilities (definition, references, hover,
  documentSymbol, configuration). Followed by `initialized` and
  `workspace/didChangeConfiguration` notifications.
- `open_document(path)` / `sync_document(path)` — Sends
  `textDocument/didOpen` and `textDocument/didChange` to keep the server's in-memory
  document in sync with the workspace file. Documents are tracked in
  `open_documents` with version numbers.
- `definition(path, line, character)`, `references(...)`, `hover(...)`,
  `document_symbols(path)` — Open/sync the document, then issue the corresponding
  `textDocument/` request. Positions are converted from 1-based line/character to
  LSP 0-based line and UTF-16 character offsets.

### 4.3 LSPManager — `manager.py`

Manages the lifecycle of Pyright language-server subprocesses, one per workspace:

- `_find_server(workspace)` — Prefers `<workspace>/node_modules/.bin/pyright-langserver`,
  falls back to a globally installed `pyright-langserver` via `shutil.which`.
- `get_client(workspace)` — Lazily starts a pyright-langserver subprocess
  (`--stdio`), creates a transport + client, initializes it, and caches the client
  keyed by resolved workspace path. Stderr is drained asynchronously and printed
  with a `[pyright]` prefix.
- `close_workspace(workspace)` — Sends `shutdown` and `exit` notifications, waits
  for the process, closes the transport, and cancels the stderr drain task.
- `close_all()` — Closes every managed workspace client.

### 4.4 LSPTool — `lsp.py`

The agent-facing wrapper registered as the `lsp` tool in `tools_config.py`.

- `_resolve_path(file_path)` — Resolves the path relative to the workspace, enforces
  that the target is inside the workspace, exists, and has a `.py` suffix.
- `execute(args)` — Dispatches to the appropriate `LSPClient` method based on
  `operation` (`definition`, `references`, `hover`, `document_symbols`), formats the
  result into a plain-text or JSON-serializable structure, and returns it.

---

## 5. Data Flow

```
┌─────────────┐      ┌──────────────────┐      ┌─────────────────────┐
│   User      │─────▶│  app/main.py     │─────▶│  parse_prompt()     │
│   (CLI)     │      │  (argparse)      │      │  (prompt_parser.py) │
└─────────────┘      └──────────────────┘      └──────────┬──────────┘
                                                         │
                                                         ▼
                                              ┌─────────────────────┐
                                              │  SYSTEM + USER msgs │
                                              └──────────┬──────────┘
                                                         │
                                              ┌──────────▼──────────┐
                                              │  run_agent_loop()   │◄──────┐
                                              │  (agent.py)         │       │
                                              └──────────┬──────────┘       │
                                                         │                  │
              tool_calls?                                │                  │
                         ┌───────yes────────┐            │                  │
                         ▼                  │            │                  │
              ┌──────────────────┐         │            │                  │
              │ handle_tool_calls│─────────┘            │                  │
              │ (tools_handler.py)│                      │                  │
              └────────┬─────────┘                      │                  │
                       │ results                         │                  │
                       ▼                                │                  │
              ┌──────────────────┐                      │                  │
              │  tool execution  │                      │                  │
              │ Read/Write/Edit/ │                      │                  │
              │ Bash/Skill/lsp   │                      │                  │
              └────────┬─────────┘                      │                  │
                       │                                │                  │
              ┌────────▼─────────┐                      │                  │
              │ append tool msgs │                      │                  │
              └──────────────────┘                      │                  │
                                                       │                  │
                                              ┌────────▼─────────┐         │
                                              │ run_agent()        │───────┘
                                              │ (agent.py)         │
                                              │ OpenAI client      │
                                              └────────┬───────────┘
                                                       │
                                              ┌────────▼───────────┐
                                              │ OpenAI-compatible  │
                                              │ chat API (OpenRouter)│
                                              └────────────────────┘
```

LSP sub-flow (when the `lsp` tool is called):

```
agent loop → tools_handler.py → LSPTool.execute() → LSPManager.get_client()
                                                ↓
                                         LSPClient (sync/open document)
                                                ↓
                                         JSONRPCTransport (stdio)
                                                ↓
                                         pyright-langserver subprocess
```

---

## 6. Design Decisions and Patterns

### Async throughout
The agent loop, LSP transport, and LSP client are all `asyncio`-based. Shell
commands and file reads are offloaded to threads where blocking I/O would block
the event loop (e.g. `asyncio.to_thread` for reading files in LSP, `subprocess`
with timeout for Bash).

### Tool-based orchestration
The model drives behavior by requesting tools rather than the agent hard-coding
steps. Each tool call appends a result message to the conversation, so the model
can observe outcomes and decide the next action — a ReAct-style loop.

### stderr for logs, stdout for answers
All logging, turn headers, and tool-call tracing go to stderr. The final
assistant text is printed to stdout, making the program usable in pipelines and
scripts.

### Local skills as markdown with YAML frontmatter
Skills are simple files in `.agent/skills/<name>/SKILL.md`. Frontmatter provides
metadata (`name`, `description`, `context`); the body contains instructions with
positional argument placeholders (`$0`, `$ARGUMENT[n]`, `$ARGUMENTS`). The
`context: fork` option runs the skill as an isolated subagent loop.

### Workspace-scoped LSP
LSP operations only work on `.py` files inside the configured workspace directory,
preventing access to files outside the project.

### No persistent state
There is no session database, conversation history persistence, or interactive
TUI. Each invocation is a single-shot CLI run (`-p` prompt), though the internal
loop supports multi-turn tool use within that run.

---

## 7. Known Limitations (from WHITEBOARD.md)

- LSP transport/client have known header-parsing and URI issues; the LSP stack
  needs stabilization before production reliance.
- Bash runs unrestricted on the host filesystem (no sandbox yet).
- Forked skills are not robustly isolated or status-tracked.
- No Docker packaging, container lifecycle, or sandbox boundary.
- No interactive TUI, session management, or persistent history.
- Tool permissions are not scoped by risk or task mode.
- Prompt/skill parsing can be brittle around paths and frontmatter.

These are tracked as future work in `WHITEBOARD.md` (Phases 0–7).

---

## 8. Testing

Tests live in `tests/` and use `pytest`. They mock the OpenAI client and API
responses, so no API key or network access is required:

- `test_agent.py` — agent loop, tool-call continuation, iteration limits, empty
  choices.
- `test_tools_handler.py` — tool execution and error handling.
- `test_skills.py` — skill discovery and invocation.
- `test_prompt_parser.py` — prompt parsing (if present).
- `test_terminal_logger.py` — logging output.
- `test_lsp_client.py` — LSP client behavior.
- `test_main.py` — CLI entry point.
- `test_helpers.py` — subprocess and skill helpers.

Run with: `uv run pytest -q` (CI runs `ruff format --check`, `ruff check`, then
`pytest`).

---

## 9. Dependencies

| Package | Purpose |
|---------|---------|
| `openai` | OpenAI-compatible chat-completion client |
| `python-dotenv` | Load `.env` environment variables |
| `pyyaml` | Parse skill `SKILL.md` YAML frontmatter |
| `pytest` | Test runner (dev) |
| `ruff` | Linting and formatting (dev) |

The LSP stack additionally requires `pyright-langserver` (Node.js) to be
installed locally in `node_modules/.bin/` or globally on `PATH`.

---

## 10. Summary

The Claude Code Agent is a layered, tool-using coding agent:

- **CLI layer** (`main.py`) handles arguments and bootstraps the loop.
- **Orchestration layer** (`agent.py`) iterates model calls and tool results.
- **Tool layer** (`tools_handler.py`) executes file, shell, skill, and LSP
  operations.
- **Prompt/skill layer** (`prompt_parser.py`, `skills_handlers.py`) converts user
  input into chat messages with local skill context.
- **LSP layer** (`services/lsp/`) provides Python code intelligence via Pyright
  over JSON-RPC 2.0 stdio.
- **Cross-cutting concerns**: configuration (`config.py`), logging
  (`terminal_logger.py`), and helpers (`helpers.py`).

The system is intentionally dependency-light, async-native, and designed to be
extended with sandboxing, policy levels, subagent roles, and a TUI as described
in the roadmap.