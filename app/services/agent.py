from openai import OpenAI

from services.tools_handler import handle_tool_calls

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

    iteration = 1

    while iteration <= max_iterations:
        chat = run_agent(model, messages, tools, API_KEY, BASE_URL)

        if not chat.choices or len(chat.choices) == 0:
            raise RuntimeError("no choices in response")

        for index, choice in enumerate(chat.choices):
            messages.append(choice.message)

            if choice.message.tool_calls:
                handle_tool_calls(messages, choice.message.tool_calls)
            else:
                return choice.message.content
                

        iteration += 1

    return "--- Maximum iteration limit reached. ---"