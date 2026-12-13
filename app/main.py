import argparse
import sys

from openai import OpenAI
from services.prompt_parser import parse_prompt
from services.tools_handler import handle_tool_calls
from utils.config import API_KEY, BASE_URL, MODEL
from utils.tools_config import tools


def run_agent(model, messages, tools):
    
    client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

    chat = client.chat.completions.create(
        model=model,
        messages=messages,
        tools=tools,
    )

    return chat

def main():
    p = argparse.ArgumentParser()
    p.add_argument("-p", required=True)
    args = p.parse_args()

    user_prompt = args.p.strip()

    if not API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not set. CodeCrafters sets it when you run `codecrafters test` or `codecrafters submit`. To run your program directly, set it to your own OpenRouter key.")

    messages = parse_prompt(user_prompt)

    print("Logs from your program will appear here!", file=sys.stderr)

    iteration = 1
    max_iter = 30

    while iteration <= max_iter:

        chat = run_agent(MODEL, messages, tools)

        if not chat.choices or len(chat.choices) == 0:
            raise RuntimeError("no choices in response")

        for index, choice in enumerate(chat.choices):
            messages.append(choice.message)

            if choice.message.tool_calls:
                handle_tool_calls(messages, choice.message.tool_calls)
            else:
                print(choice.message.content)
                return
        
        iteration += 1
    
    print("--- Maximum iteration limit reached. ---")


if __name__ == "__main__":
    main()
