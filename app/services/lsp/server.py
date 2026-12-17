import asyncio


async def start_server():
    process = asyncio.create_subprocess_exec(
        "pyright-langserver",
        "--stdio",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    print("Language server started:", process.pid)

    await process.wait()
