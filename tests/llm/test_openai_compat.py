"""Offline HTTP contract tests; only the marked integration test uses Ollama."""

import json

import httpx
import pytest

from benchagent.config import RunConfig, load_config
from benchagent.llm.base import LLMBackend, LLMError, ToolCall
from benchagent.llm.openai_compat import OpenAICompatBackend

MESSAGES = [{"role": "user", "content": "Measure voltage at node out using the tool."}]
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "measure_voltage",
            "description": "Measure voltage at a node.",
            "parameters": {
                "type": "object",
                "properties": {"node": {"type": "string"}},
                "required": ["node"],
            },
        },
    }
]


def backend_for(message, usage=None):
    raw = {"choices": [{"message": message}]}
    if usage is not None:
        raw["usage"] = usage
    return OpenAICompatBackend(
        RunConfig("https://llm.invalid/v1", "test-model"),
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=raw)),
    )


def test_backend_is_abstract():
    with pytest.raises(TypeError):
        LLMBackend()


@pytest.mark.parametrize("think,effort", [(None, None), (False, "none"), (True, "medium")])
def test_plain_reply_and_request(think, effort):
    raw = {
        "choices": [{"message": {"content": "Measure out."}}],
        "usage": {"prompt_tokens": 17, "completion_tokens": 4},
    }

    def handle(request):
        assert request.method == "POST"
        assert str(request.url) == "https://llm.invalid/v1/chat/completions"
        assert request.extensions["timeout"] == dict.fromkeys(
            ["connect", "read", "write", "pool"], 7.0
        )
        expected = {
            "model": "test-model",
            "messages": MESSAGES,
            "tools": TOOLS,
            "temperature": 0.2,
            "seed": 42,
            "max_tokens": 55,
        }
        if effort is not None:
            expected["reasoning_effort"] = effort
        assert json.loads(request.content) == expected
        return httpx.Response(200, json=raw)

    config = RunConfig(
        "https://llm.invalid/v1/",
        "test-model",
        temperature=0.2,
        seed=42,
        max_tokens=55,
        timeout_s=7.0,
        think=think,
    )
    response = OpenAICompatBackend(config, httpx.MockTransport(handle)).chat(MESSAGES, TOOLS)
    assert response.content == "Measure out."
    assert response.reasoning is None
    assert response.tool_calls == []
    assert (response.prompt_tokens, response.completion_tokens) == (17, 4)
    assert response.latency_s >= 0
    assert response.raw == raw


def test_tool_reply_keeps_argument_string_and_missing_usage():
    arguments = '{"node": "out"}'
    response = backend_for(
        {
            "content": None,
            "tool_calls": [
                {"id": "abc", "function": {"name": "measure_voltage", "arguments": arguments}}
            ],
        }
    ).chat(MESSAGES, TOOLS)
    assert response.content == ""
    assert response.tool_calls == [ToolCall("abc", "measure_voltage", arguments)]
    assert response.prompt_tokens is None
    assert response.completion_tokens is None


@pytest.mark.parametrize("field", ["reasoning", "reasoning_content"])
def test_thinking_and_separate_reasoning(field):
    response = backend_for(
        {
            "content": "<think>First\nthought.</think> Answer. <think>Second.</think>",
            field: "Server thought.",
        }
    ).chat([], [])
    assert response.content == "Answer."
    assert response.reasoning == "Server thought.\nFirst\nthought.\nSecond."
    assert "<think>" in response.raw["choices"][0]["message"]["content"]


def test_think_block_without_separate_field():
    response = backend_for({"content": "<think>Check divider.</think>2.5 V"}).chat([], [])
    assert response.reasoning == "Check divider."
    assert response.content == "2.5 V"


@pytest.mark.parametrize("field", ["reasoning", "reasoning_content"])
def test_separate_reasoning_without_content(field):
    response = backend_for({field: "Check divider."}).chat([], [])
    assert response.reasoning == "Check divider."
    assert response.content == ""


def test_generated_ids_are_distinct_and_preserve_supplied_ids():
    function = {"name": "measure_voltage", "arguments": '{"node":"out"}'}
    backend = backend_for(
        {
            "tool_calls": [
                {"function": function},
                {"id": "call_1", "function": function},
                {"id": None, "function": function},
            ]
        }
    )
    first = backend.chat([], []).tool_calls
    second = backend.chat([], []).tool_calls
    assert first[1].id == second[1].id == "call_1"
    generated = [calls[index].id for calls in (first, second) for index in (0, 2)]
    assert len(set(generated)) == 4
    assert all(call_id.startswith("call_") and call_id != "call_1" for call_id in generated)


@pytest.mark.parametrize("status", [400, 401, 500])
def test_http_error_is_truncated(status):
    backend = OpenAICompatBackend(
        RunConfig("https://llm.invalid", "test"),
        httpx.MockTransport(lambda request: httpx.Response(status, text="failure " + "x" * 2000)),
    )
    with pytest.raises(LLMError, match=f"HTTP {status}: failure") as exc:
        backend.chat([], [])
    assert len(str(exc.value)) < 1100


@pytest.mark.parametrize("error", [httpx.ReadTimeout, httpx.ConnectError])
def test_transport_error(error):
    def handle(request):
        raise error("unavailable", request=request)

    backend = OpenAICompatBackend(
        RunConfig("https://llm.invalid", "test"), httpx.MockTransport(handle)
    )
    with pytest.raises(LLMError, match=f"{error.__name__}: unavailable"):
        backend.chat([], [])


@pytest.mark.parametrize("body", ["not json", "{}", '{"choices": []}'])
def test_malformed_response(body):
    backend = OpenAICompatBackend(
        RunConfig("https://llm.invalid", "test"),
        httpx.MockTransport(lambda request: httpx.Response(200, text=body)),
    )
    with pytest.raises(LLMError, match="Invalid chat response"):
        backend.chat([], [])


@pytest.mark.parametrize("configured,exists", [(True, True), (True, False), (False, True)])
def test_auth_header(monkeypatch, configured, exists):
    monkeypatch.delenv("BENCHAGENT_TEST_API_KEY", raising=False)
    if exists:
        monkeypatch.setenv("BENCHAGENT_TEST_API_KEY", "test-secret")

    def handle(request):
        if configured and exists:
            assert request.headers["Authorization"] == "Bearer test-secret"
        else:
            assert "Authorization" not in request.headers
        return httpx.Response(200, json={"choices": [{"message": {"content": "OK"}}]})

    config = RunConfig(
        "https://llm.invalid",
        "test",
        api_key_env="BENCHAGENT_TEST_API_KEY" if configured else None,
    )
    OpenAICompatBackend(config, httpx.MockTransport(handle)).chat([], [])


@pytest.mark.ollama
def test_real_ollama_tool_call():
    backend = OpenAICompatBackend(load_config("configs/ollama-qwen3-4b.toml"))
    response = backend.chat(MESSAGES, TOOLS)
    assert response.tool_calls
    call = response.tool_calls[0]
    assert call.name == "measure_voltage"
    assert json.loads(call.arguments_json) == {"node": "out"}


def test_client_reused_and_closed():
    backend = backend_for({"content": "ok"})
    assert backend._client is None
    backend.chat([], [])
    client = backend._client
    backend.chat([], [])
    assert backend._client is client
    backend.close()
    assert client.is_closed
    assert backend._client is None
