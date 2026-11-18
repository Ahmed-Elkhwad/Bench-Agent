"""Provider-independent chat contract."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class ToolCall:
    id: str
    name: str
    arguments_json: str


@dataclass
class ChatResponse:
    content: str
    reasoning: str | None
    tool_calls: list[ToolCall]
    prompt_tokens: int | None
    completion_tokens: int | None
    latency_s: float
    raw: dict


class LLMError(RuntimeError):
    """A chat request failed or the server returned an invalid response."""


class LLMBackend(ABC):
    @abstractmethod
    def chat(self, messages: list[dict], tools: list[dict]) -> ChatResponse:
        """Request one assistant reply, including any tool calls."""
