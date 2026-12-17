import asyncio
import json
from typing import Any, Callable

class JSONRPCTransport:
    
    def __init__(self, process):
        self.process = process

        self._next_id = 0
        self._pending : dict[int, asyncio.Future] = {}

        self._write_lock = asyncio.Lock()
        self._reader_task = None

        self._request_handler: Callable | None = None
        self.notifications = asyncio.Queue()
    
    async def _start(self):
        self._reader_task = asyncio.create_task(self._read_loop())
    
    async def _send(self, message: dict):
        body = json.dumps(message).encode("utf-8")

        header = (
            f"Content-Length: {len(body)}\r\n"
            "\r\n"
        ).encode("ascii")

        async with self._write_lock:
            self.process.stdin.write(header + body)
            await self.process.stdin.drain()
        
    async def request(
        self,
        method: str,
        params: dict | None = None,
        timeout: float = 30,
    ) -> Any:
        self._next_id += 1
        request_id = self._next_id

        future = asyncio.get_running_loop().create_future()
        self._pending[request_id] = future

        await self._send(
            {
                "jsonrpc": "2.0",
                "id" : request_id,
                "method": method,
                "params": params or {},
            }
        )

        try:
            return await asyncio.wait_for(future, timeout)
        finally:
            self._pending.pop(request_id, None)
    
    async def notify(
        self,
        method: str,
        params: dict | None = None,
    ):
        await self._send(
            {
                "jsonrpc": "2.0",
                "method": method,
                "params": params or {},
            }
        )

    async def _read_message(self) -> dict:
        headers = {}

        while True:
            line = await self.process.stdout.readline()

            if not line:
                raise EOFError("Language server closed stdout.")
            
            if line in (b"\r\n", b"\n"):
                break
                
            key, value = line.decode("ascii").split(":", 1)
            headers[key.strip().lower()] = value.strip()
        
        content_length = int(headers.get('content-length'))
        body = await self.process.stdout.readexactly(content_length)

        return json.loads(body.decode("utf-8"))

    async def _read_loop(self):
        try:
            while True:
                message = await self._read_message()

                # Responses to the requests we sent
                if 'id' in message and (
                    "result" in message or
                    "error" in message
                ):
                    future = self._pending.get(message['id'])
                    
                    if future and not future.done():
                        if "error" in message:
                            future.set_exception(
                                RuntimeError(str(message["error"]))
                            )
                        else:
                            future.set_result(message["result"])

                # Requests initiated by the server
                elif 'id' in message and 'method' in message:
                    await self._handle_server_request(message)
                
                # Notifications sent by the server
                elif 'method' in message:
                    await self.notifications.put(message)
        
        except asyncio.CancelledError:
            raise

        except Exception as e:
            for future in self._pending.values():
                if not future.done():
                    future.set_exception(e)
    
    async def _handle_server_request(self, message):
        method = message["method"]
        request_id = message["id"]
        params = message.get("params", {})

        # If pyright asks for workspace configurations
        if method == "workspace/configuration":
            items = params.get("items", [])
            result = [{} for _ in items]
        
        else:
            result = None

        await self._send({
            "jsonrpc":"2.0",
            "id":request_id,
            "result":result
        })
    
    async def close(self):
        if self._reader_task:
            self._reader_task.cancel() # cancels the task
            await asyncio.gather( # waits for the task to finishi
                self._reader_task,
                return_exceptions=True,
            )