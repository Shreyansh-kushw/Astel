import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

import main


def test_main_requires_api_key(monkeypatch):
    monkeypatch.setattr("sys.argv", ["main.py", "-p", "hello"])
    monkeypatch.setattr(main, "API_KEY", None)

    with pytest.raises(RuntimeError, match="OPENROUTER_API_KEY is not set"):
        asyncio.run(main.main())


def test_main_prints_final_assistant_response(monkeypatch, capsys):
    messages = [{"role": "user", "content": "hello"}]
    monkeypatch.setattr("sys.argv", ["main.py", "-p", "  hello  "])
    monkeypatch.setattr(main, "API_KEY", "test-key")
    monkeypatch.setattr(main, "parse_prompt", AsyncMock(return_value=messages))
    manager = Mock()
    manager.close_all = AsyncMock()
    lsp_tool = object()
    monkeypatch.setattr(main, "LSPManager", Mock(return_value=manager))
    monkeypatch.setattr(main, "LSPTool", Mock(return_value=lsp_tool))
    run_agent_loop = AsyncMock(return_value="Hello there")
    monkeypatch.setattr(main, "run_agent_loop", run_agent_loop)

    asyncio.run(main.main())

    run_agent_loop.assert_called_once_with(
        main.MODEL,
        messages,
        main.tools,
        max_iterations=30,
        API_KEY="test-key",
        BASE_URL=main.BASE_URL,
        lsp_tool=lsp_tool,
    )
    manager.close_all.assert_awaited_once_with()
    captured = capsys.readouterr()
    assert captured.out == "Hello there\n"
    assert "Logs from your program" in captured.err
