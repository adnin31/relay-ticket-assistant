"""OpenAICompatibleClient against a mocked HTTP provider (no network)."""

import asyncio
import json

import httpx
import pytest

from app import llm


def _client_with(monkeypatch, handler):
    real = httpx.AsyncClient
    monkeypatch.setattr(llm.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    return llm.OpenAICompatibleClient()


def test_parses_tool_calls_and_usage(monkeypatch):
    def handler(request):
        assert json.loads(request.content)["tools"] == [{"x": 1}]
        return httpx.Response(200, json={
            "usage": {"total_tokens": 42},
            "choices": [{"message": {"content": None, "tool_calls": [
                {"id": "a", "function": {"name": "get_ticket", "arguments": '{"ticket_id": 7}'}},
                {"id": "b", "function": {"name": "get_ticket", "arguments": "{not json"}}]}}]})

    client = _client_with(monkeypatch, handler)
    resp = asyncio.run(client.complete([{"role": "user", "content": "hi"}], [{"x": 1}]))
    assert resp.tool_calls[0] == llm.ToolCall("a", "get_ticket", {"ticket_id": 7})
    assert resp.tool_calls[1].arguments == {"_invalid_json": "{not json"}
    assert client.last_usage == {"total_tokens": 42}


def test_provider_error_raises(monkeypatch):
    client = _client_with(monkeypatch, lambda r: httpx.Response(429, json={"error": "rate"}))
    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(client.complete([], []))
