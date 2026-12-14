import sys

from openai import OpenAI


def run_agent(model, messages, tools, API_KEY, BASE_URL):
    """Send one chat-completion request and return the provider response."""

    client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

    chat = client.chat.completions.create(
        model=model,
        messages=messages,
        tools=tools,
    )

    return chat


def run_agent_loop(model, messages, tools, max_iterations, API_KEY, BASE_URL):
    from services.tools_handler import handle_tool_calls

    iteration = 1

    while iteration <= max_iterations:
        print(
            f"[agent] Iteration {iteration}/{max_iterations}: sending request",
            file=sys.stderr,
        )
        chat = run_agent(model, messages, tools, API_KEY, BASE_URL)

        if not chat.choices:
            raise RuntimeError("no choices in response")

        for choice in chat.choices:
            messages.append(choice.message)

            if choice.message.tool_calls:
                print(
                    f"[agent] Assistant requested {len(choice.message.tool_calls)} tool call(s)",
                    file=sys.stderr,
                )
                handle_tool_calls(messages, choice.message.tool_calls)
            else:
                if choice.message.content:
                    print(f"[agent] Assistant: {choice.message.content}", file=sys.stderr)
                return choice.message.content

        iteration += 1

    print("[agent] Maximum iteration limit reached", file=sys.stderr)
    return "--- Maximum iteration limit reached. ---"
