import asyncio 
import shutil
from pathlib import Path

from app.services.lsp.transport import JSONRPCTransport
from app.services.lsp.client import LSPClient

class LSPManager:
    def __init__(self):
        self.clients: dict[Path, LSPClient] = {}
        self.processes = {}
        self.stderr_tasks = {}
    
    def _find_server(self, workspace: Path) -> str:
        # Prefers the pyright installation in this folder's node_modules
        local = workspace / "node_modules" / ".bin" / "pyright-langserver"

        if local.exists():
            return str(local)
        
        # Fall back to global installation
        executable = shutil.which("pyright-langserver")

        if executable:
            return executable
        
        raise RuntimeError(
            "Pyright language server not found."
            "Install it with npm intall pyright."
        )
    
    async def _drain_stderr(self, process):
        while True:
            line = await process.stderr.readline()

            if not line:
                break

            print("[pyright]", line.decode(errors="replace").rstrip())
    
    async def get_client(self, workspace:Path) -> LSPClient:
        workspace = workspace.resolve()

        if workspace in self.clients:
            return self.clients[workspace]
        
        executable = self._find_server(workspace)

        process = await asyncio.create_subprocess_exec(
            executable,
            "--stdio",
            cwd=workspace,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        self.processes[workspace] = process

        self.stderr_tasks[workspace] = asyncio.create_task(
            self._drain_stderr(process)
        )

        transport = JSONRPCTransport(process)
        await transport._start()

        client = LSPClient(transport, workspace)
        
        try:
            await client.initialize()
        except Exception:
            await transport.close()
            process.kill()
            await process.wait()
            raise

        self.clients[workspace] = client

        return client
    
    async def close_workspace(self, workspace:Path):
        workspace = workspace.resolve()

        client = await self.get_client(workspace)
        process = self.processes.pop(workspace)

        if client is None or process is None:
            return
        
        try:
            await client.transport.request("shutdown", timeout=5)
            await client.transport.notify("exit")
            await asyncio.wait_for(process.wait(), timeout=5)
        
        except Exception:
            if process.returncode is None:
                process.kill()
                await process.wait()
        
        finally:
            await client.transport.close()
            
            task = self.stderr_tasks.pop(workspace, None)
            if task:
                await asyncio.gather(task, return_exceptions=True)
    
    async def close_all(self):
        for workspace in list(self.clients):
            await self.close_workspace(workspace)
