"""The model interface the assistant must use. This file is part of the contract.

Keep `LLMClient`, `LLMResponse`, `ToolCall` and `get_llm` as they are: our
tests replace `get_llm` with their own client through FastAPI's
`app.dependency_overrides`. You may add another client class (for another
provider) and change which one `get_llm` returns.

Messages use the OpenAI chat format:
    {"role": "system" | "user" | "assistant" | "tool", "content": str, ...}
An assistant message that calls tools carries "tool_calls"; each tool result
is a {"role": "tool", "tool_call_id": ..., "content": ...} message.
"""

from dataclasses import dataclass, field
from typing import Protocol

import httpx

from app import config


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class LLMResponse:
    text: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)


class LLMClient(Protocol):
    async def complete(self, messages: list[dict], tools: list[dict]) -> LLMResponse: ...


class OpenAICompatibleClient:
    """Works with any provider that offers an OpenAI-compatible chat endpoint.

    After each call, `last_usage` holds the provider's token usage (if it sent
    any), so the assistant can record cost without changing `LLMResponse`.
    """

    def __init__(self):
        self.last_usage: dict | None = None

    async def complete(self, messages: list[dict], tools: list[dict]) -> LLMResponse:
        import json

        async with httpx.AsyncClient(timeout=config.LLM_TIMEOUT_S) as client:
            r = await client.post(
                f"{config.LLM_BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
                json={"model": config.LLM_MODEL, "messages": messages, "tools": tools,
                      "temperature": 0},
            )
        r.raise_for_status()
        data = r.json()
        self.last_usage = data.get("usage")
        msg = data["choices"][0]["message"]
        calls = []
        for c in msg.get("tool_calls") or []:
            try:
                args = json.loads(c["function"]["arguments"] or "{}")
            except json.JSONDecodeError:
                args = {"_invalid_json": c["function"]["arguments"]}
            calls.append(ToolCall(c["id"], c["function"]["name"], args))
        return LLMResponse(text=msg.get("content"), tool_calls=calls)


class ScriptedLLM:
    """A fake model for tests: returns the responses you give it, in order.

    It records every `messages` list it was called with in `self.calls`.
    """

    def __init__(self, responses: list[LLMResponse]):
        self.responses = list(responses)
        self.calls: list[list[dict]] = []

    async def complete(self, messages: list[dict], tools: list[dict]) -> LLMResponse:
        self.calls.append([dict(m) for m in messages])
        if self.responses:
            return self.responses.pop(0)
        return LLMResponse(text="Done.")


def get_llm() -> LLMClient:
    return OpenAICompatibleClient()
