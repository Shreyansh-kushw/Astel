import argparse
import sys

from services.agent import run_agent_loop
from services.prompt_parser import parse_prompt
from services.tools_handler import handle_tool_calls
from utils.config import API_KEY, BASE_URL, MODEL
from utils.tools_config import tools

def main():
    """Parse command-line input and run the interactive agent loop."""

    p = argparse.ArgumentParser()
    p.add_argument("-p", required=True)
    args = p.parse_args()

    user_prompt = args.p.strip()

    if not API_KEY:
        raise RuntimeError(
            "OPENROUTER_API_KEY is not set. Set it in your environment or in a .env file at the project root."
        )

    messages = parse_prompt(user_prompt)

    print("Logs from your program will appear here!", file=sys.stderr)

    response = run_agent_loop(MODEL, messages, tools, max_iterations=30, API_KEY=API_KEY, BASE_URL=BASE_URL)

    print(response)


if __name__ == "__main__":
    main()
