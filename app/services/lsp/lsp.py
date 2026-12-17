from pathlib import Path
from urllib.parse import urlparse, unquote
from urllib.request import url2pathname

from services.lsp.manager import LSPManager


class LSPTool:
    def __init__(self, manager: LSPManager, workspace: Path):
        self.manager = manager
        self.workspace = workspace.resolve()

    def _resolve_path(self, file_path: str) -> Path:
        path = Path(file_path)

        if not path.is_absolute():
            path = self.workspace / path

        path = path.resolve()

        if not path.is_relative_to(self.workspace):
            raise ValueError("File is outside the workspace")
        if not path.is_file():
            raise FileNotFoundError(f"File not found: {path}")
        if path.suffix != ".py":
            raise ValueError("Only python files are supported.")
        
        return path

    def _location_to_dict(self, location):
        uri = location.get("uri") or location.get("targetUri")

        if not uri:
            return location

        parsed = urlparse(uri)
        path = Path(url2pathname(unquote(parsed.path)))

        range_data = (
            location.get("range")
            or location.get("targetSelectionRange")
            or location.get("targetRange")
        )

        return {
            "file": str(path),
            "range": range_data,
        }

    def _format_result(self, operation, result):
        if operation in ("definition", "references"):
            if result is None:
                return "No results found."

            if isinstance(result, dict):
                result = [result]

            return [self._location_to_dict(item) for item in result]

        if operation == "hover":
            if not result:
                return "No hover information available."

            contents = result.get("contents")

            if isinstance(contents, dict):
                return contents.get("value", str(contents))

            if isinstance(contents, list):
                return "\n".join(
                    item.get("value", str(item))
                    if isinstance(item, dict)
                    else str(item)
                    for item in contents
                )

            return contents

        if operation == "document_symbols":
            return result or "No symbols found."

        return result

    async def execute(self, args: dict):
        operation = args["operation"]
        path = self._resolve_path(args["file_path"])

        client = await self.manager.get_client(self.workspace)

        # Synchronizing the document before asking questions about it
        await client.sync_document(path)

        if operation == "definition":
            result = await client.definition(
                path,
                args["line"],
                args["character"],
            )
        elif operation == "references":
            result = await client.references(
                path,
                args["line"],
                args["character"],
                args.get("include_declaration", True),
            )
        elif operation == "hover":
            result = await client.hover(
                path,
                args["line"],
                args["character"],
            )
        elif operation == "document_symbols":
            result = await client.document_symbols(path)
        else:
            raise ValueError(f"Unsupported LSP operation: {operation}")

        return self._format_result(operation, result)
