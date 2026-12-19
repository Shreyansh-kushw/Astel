import sys

from openai import AsyncOpenAI
from services.terminal_logger import (
    log_assistant_message,
    log_iteration,
    log_iteration_limit,
)


async def run_agent(model, messages, tools, API_KEY, BASE_URL):
    """Send one chat-completion request and return the provider response."""

    client = AsyncOpenAI(api_key=API_KEY, base_url=BASE_URL)

    chat = await client.with_options(max_retries=5).chat.completions.create(
        model=model,
        messages=messages,
        tools=tools,
    )

    return chat


async def run_agent_loop(
    model, messages, tools, max_iterations, API_KEY, BASE_URL, lsp_tool
):
    from services.tools_handler import handle_tool_calls

    iteration = 1

    while iteration <= max_iterations:
        log_iteration(iteration, max_iterations)
        chat = await run_agent(model, messages, tools, API_KEY, BASE_URL)

        if not chat.choices:
            raise RuntimeError("no choices in response")

        for choice in chat.choices:
            messages.append(choice.message)
            log_assistant_message(choice.message.content)

            if choice.message.tool_calls:
                print(
                    f"[Agent] Requested {len(choice.message.tool_calls)} tool call(s).",
                    file=sys.stderr,
                )
                await handle_tool_calls(messages, choice.message.tool_calls, lsp_tool)
            else:
                return choice.message.content

        iteration += 1

    log_iteration_limit()
    return "--- Maximum iteration limit reached. ---"
