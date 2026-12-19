from pydantic import BaseModel, Field


class ToolCall(BaseModel):
    tool_id: str
    name: str
    arguments: str | None = Field(default=None)
    response: str | None = Field(default=None)


class ToolResponse(BaseModel):
    role: str
    tool_call_id: str
    content: str


class Messages(BaseModel):
    role: str
    content: str | None
    tool_calls: bool = Field(default=False)
    tool: list[ToolCall] | None = Field(default=None)
