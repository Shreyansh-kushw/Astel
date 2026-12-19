from collections.abc import Mapping

from pydantic import BaseModel, Field


class MessageSchema(BaseModel, Mapping[str, object]):
    """Base schema shared by chat messages and tool responses."""

    def __getitem__(self, key: str):
        if key not in type(self).model_fields:
            raise KeyError(key)
        return getattr(self, key)

    def __iter__(self):
        return iter(self.model_dump(exclude_none=True))

    def __len__(self):
        return len(self.model_dump(exclude_none=True))

    def __eq__(self, other):
        if isinstance(other, Mapping):
            return all(
                hasattr(self, key) and getattr(self, key) == value
                for key, value in dict(other).items()
            )
        return super().__eq__(other)

    def get(self, key: str, default=None):
        return getattr(self, key, default)

    def to_api_dict(self) -> dict:
        raise NotImplementedError


class ToolCall(BaseModel):
    tool_id: str
    name: str
    arguments: str | None = Field(default=None)
    response: str | None = Field(default=None)


class ToolResponse(MessageSchema):
    role: str
    tool_call_id: str
    content: str

    def to_api_dict(self) -> dict:
        return {
            "role": self.role,
            "tool_call_id": self.tool_call_id,
            "content": self.content,
        }


class Messages(MessageSchema):
    role: str
    content: str | None = Field(default=None)
    tool_calls: bool = Field(default=False)
    tool: list[ToolCall] | None = Field(default=None)

    def to_api_dict(self) -> dict:
        message: dict = {"role": self.role, "content": self.content}
        if self.tool_calls and self.tool:
            message["tool_calls"] = [
                {
                    "id": tool.tool_id,
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "arguments": tool.arguments,
                    },
                }
                for tool in self.tool
            ]
        return message


def serialize_message(message) -> dict:
    """Convert a stored message or plain dict into an API chat message."""

    if isinstance(message, MessageSchema):
        return message.to_api_dict()
    if isinstance(message, dict):
        return message
    raise TypeError(f"Unsupported message type: {type(message).__name__}")
