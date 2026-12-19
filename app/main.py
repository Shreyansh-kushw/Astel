import argparse
import sys
import asyncio
from pathlib import Path

from services.lsp.manager import LSPManager
from services.lsp.lsp import LSPTool
from services.agent import run_agent_loop
from services.prompt_parser import parse_prompt
from utils.config import API_KEY, BASE_URL, MODEL
from utils.tools_config import tools


async def main():
    """Parse command-line input and run the interactive agent loop."""

    p = argparse.ArgumentParser()
    p.add_argument("-p", required=True)
    p.add_argument("-d", default="")
    args = p.parse_args()

    user_prompt = args.p.strip()

    if not API_KEY:
        raise RuntimeError(
            "OPENROUTER_API_KEY is not set. Set it in your environment or in a .env file at the project root."
        )

    workspace = Path(args.d.strip()) or Path.cwd()

    lsp_manager = LSPManager()
    lsp_tool = LSPTool(lsp_manager, workspace)

    messages = await parse_prompt(user_prompt, lsp_tool=lsp_tool)

    print("Logs from your program will appear here!", file=sys.stderr)

    try:
        response = await run_agent_loop(
            MODEL,
            messages,
            tools,
            max_iterations=30,
            API_KEY=API_KEY,
            BASE_URL=BASE_URL,
            lsp_tool=lsp_tool,
        )
        print(response)

    finally:
        await lsp_manager.close_all()


if __name__ == "__main__":
    asyncio.run(main())
