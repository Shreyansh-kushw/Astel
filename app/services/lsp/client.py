import asyncio
from pathlib import Path

class LSPClient:

    def __init__(self, transport, workspace: Path):
        self.transport = transport
        self.workspace = workspace.resolve()

        self.open_documents: dict[str, dict] = {}
    
    def _uri(self, path: Path) -> str:
        return path.resolve().as_uri()

    def _position(self, path: Path, line: int, character: int):
        if line < 1 or character < 1:
            raise ValueError("Line and character must be >= 1")

        uri = self._uri(path)
        document = self.open_documents.get(uri, None)

        if not document:
            raise RuntimeError("The document is not open.")
        
        text = document["text"]
        lines = text.splitlines()

        if line > len(lines):
            raise ValueError("Line is outside the document.")
        
        line_text = lines[line - 1]
        prefix = line_text[:character - 1]

        utf_16_length = len(prefix.encode("utf-16-le")) // 2

        return {
            "line": line - 1,
            "character": utf_16_length
        }
    
    async def initialize(self):
        uri = self._uri(self.workspace)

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
        uri = self._uri(path)

        if uri in self.open_documents:
            return
        
        text = await asyncio.to_thread(
            path.read_text,
            encoding="utf-8",
        )

        await self.transport.notify(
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

        self.open_documents[uri] = {
            "path":uri,
            "text": text,
            "version": 1,
        }
    
    async def sync_document(self, path:Path):
        path = path.resolve()
        uri = self._uri(path)

        text = await asyncio.to_thread(
            path.read_text,
            encoding="utf-8",
        )

        if uri not in self.open_documents:
            await self.open_document(path)
            return
        
        document = self.open_documents[uri]
        document["version"] += 1
        document["text"] = text

        await self.transport.notify(
            "textDocument/didChange",
            {
                "textDocument": {
                    "uri" : uri,
                    "version": document["version"],
                },
                "contentChanges": [
                    {"text": text}
                ]
            }
        ) 

    async def definition(self, path: Path, line:int, character: int):
        await self.open_document(path)

        return await self.transport.request(
            "textDocument/definition",
            {
                "textDocument":{
                    "uri":self._uri(path),
                },
                "position": self._position(path, line, character)
            }
        )
    
    async def references(
        self,
        path: Path,
        line: int,
        character: int,
        include_declaration: bool = True,
    ):
        await self.open_document(path)

        return await self.transport.request(
            "textDocument/references",
            {
                "textDocument":{
                    "uri":self._uri(path)
                },
                "position":self._position(path, line, character),
                "context": {
                    "includeDeclaration":include_declaration
                }
            }
        )
    
    async def hover(self, path: Path, line: int, character: int):
        await self.open_document(path)

        return await self.transport.request(
            "textDocument/hover",
            {
                "textDocument": {
                    "uri": self._uri(path)
                },
                "position": self._position(path, line, character)
            }
        )
    
    async def document_symbols(self, path: Path):
        await self.open_document(path)

        return await self.transport.request(
            "textDocument/documentSymbol",
            {
                "textDocument": {"uri": self._uri(path)}
            },
        )
