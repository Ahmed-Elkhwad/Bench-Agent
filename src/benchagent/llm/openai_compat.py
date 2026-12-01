"""Synchronous adapter for OpenAI-compatible chat completion servers."""

import os
import re
from itertools import count
from time import perf_counter

import httpx

from benchagent.config import RunConfig
from benchagent.llm.base import ChatResponse, LLMBackend, LLMError, ToolCall

_BODY_LIMIT = 1000


class OpenAICompatBackend(LLMBackend):
    def __init__(self, config: RunConfig, transport: httpx.BaseTransport | None = None):
        self.config = config
        self._transport = transport
        self._call_ids = count(1)
        self._client: httpx.Client | None = None

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None

    def chat(self, messages: list[dict], tools: list[dict]) -> ChatResponse:
        headers = {}
        key = os.environ.get(self.config.api_key_env) if self.config.api_key_env else None
        if key is not None:
            headers["Authorization"] = f"Bearer {key}"
        payload = {
            "model": self.config.model,
            "messages": messages,
            "tools": tools,
            "temperature": self.config.temperature,
            "seed": self.config.seed,
            "max_tokens": self.config.max_tokens,
        }
        if self.config.think is not None:
            payload["reasoning_effort"] = "medium" if self.config.think else "none"
        started = perf_counter()
        try:
            if self._client is None:
                self._client = httpx.Client(
                    transport=self._transport, timeout=self.config.timeout_s
                )
            response = self._client.post(
                f"{self.config.base_url.rstrip('/')}/chat/completions",
                json=payload,
                headers=headers,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise LLMError(
                f"HTTP {exc.response.status_code}: {exc.response.text[:_BODY_LIMIT]}"
            ) from exc
        except httpx.RequestError as exc:
            # A transport failure has no HTTP status or response body.
            raise LLMError(f"{type(exc).__name__}: {str(exc)[:_BODY_LIMIT]}") from exc
        latency_s = perf_counter() - started
        try:
            raw = response.json()
            message = raw["choices"][0]["message"]
            content = message.get("content") or ""
            thoughts = re.findall(r"<think>(.*?)</think>", content, flags=re.DOTALL)
            content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
            reasoning = message.get("reasoning") or message.get("reasoning_content")
            reasoning_parts = ([reasoning] if reasoning else []) + thoughts
            calls = message.get("tool_calls") or []
            used_ids = {call["id"] for call in calls if call.get("id")}
            tool_calls = []
            for call in calls:
                call_id = call.get("id")
                if not call_id:
                    call_id = f"call_{next(self._call_ids)}"
                    while call_id in used_ids:
                        call_id = f"call_{next(self._call_ids)}"
                    used_ids.add(call_id)
                tool_calls.append(
                    ToolCall(call_id, call["function"]["name"], call["function"]["arguments"])
                )
            usage = raw.get("usage") or {}
            return ChatResponse(
                content=content,
                reasoning="\n".join(reasoning_parts) if reasoning_parts else None,
                tool_calls=tool_calls,
                prompt_tokens=usage.get("prompt_tokens"),
                completion_tokens=usage.get("completion_tokens"),
                latency_s=latency_s,
                raw=raw,
            )
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            raise LLMError(
                f"Invalid chat response (HTTP {response.status_code}): "
                f"{response.text[:_BODY_LIMIT]}"
            ) from exc
