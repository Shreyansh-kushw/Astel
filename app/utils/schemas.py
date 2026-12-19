from pydantic import BaseModel, Field

class ToolCall(BaseModel):
    tool_id: str
    tool_type: str
    name: str
    arguments: dict | None
    response: str | None


class Messages(BaseModel):
    role: str
    content: str | None
    tool_calls: bool
    tool: list[ToolCall] | None
    finish_reason: str | None
