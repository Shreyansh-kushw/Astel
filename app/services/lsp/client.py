import asyncio
from pathlib import Path

class LSPClient:

    def __init__(self, transport, workspace: Path):
        self.transport = transport
        self.workspace = workspace.resolve()

        self.open_documents: dict[str, dict] = {}
    
    def _url(self, path: Path) -> str:
        return path.resolve().as_uri()
    
    async def initialize(self):
        uri = self._url(self.workspace)

        result = await self.transport.request(
            "initialize",
            {
                "processId": None,
                "clientInfo": {
                    "name": "astel-agent",
                    "version": "0.1.0",
                },
                "rootUri": uri,
                "workspaceFolders": [
                    {
                        "uri": uri,
                        "name": self.workspace.name,
                    }
                ],
                "capabilities": {
                    "workspace": {
                        "configuration": True,
                        "workspaceFolders": True,
                    },
                    "textDocument": {
                        "synchronization": {
                            "dynamicRegistration": False,
                        },
                        "definition": {
                            "dynamicRegistration": False,
                            "linkSupport": True,
                        },
                        "references": {
                            "dynamicRegistration": False,
                        },
                        "hover": {
                            "dynamicRegistration": False,
                            "contentFormat": ["markdown", "plaintext"],
                        },
                        "documentSymbol": {
                            "dynamicRegistration": False,
                        },
                    },
                },
            },
        )

        self.server_capabilities = result.get("capabilities", {})

        await self.transport.notify("initialized", {})

        await self.transport.notify(
            "workspace/didChangeConfiguration",
            {
                "settings": {
                    "python": {
                        "analysis": {
                            "autoSearchPaths": True,
                            "useLibraryCodeForTypes": True,
                            "diagnosticMode": "workspace",
                        }
                    }
                }
            },
        )

        return result
    
    async def open_document(self, path:Path):
        path = path.resolve()
        url = self._url(path)

        if url in self.open_documents:
            return
        
        text = await asyncio.to_thread(
            path.read_text,
            encoding="utf-8",
        )

        self.transport.notify(
            "textDocument/didOpen",
            {
                "textDocument": {
                    "uri": uri,
                    "languageId": "python",
                    "version": 1,
                    "text": text,
                }
            },
        )

