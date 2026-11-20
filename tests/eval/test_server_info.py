"""Offline Ollama metadata contracts."""

import httpx
import pytest

from benchagent.config import RunConfig
from benchagent.eval.server_info import ollama_info

CONFIG = RunConfig("http://localhost:11434/v1/", "qwen3:8b")


def test_digest_and_context_warning(capsys):
    def handle(request):
        assert request.url.path in ("/api/tags", "/api/ps")
        return httpx.Response(
            200,
            json={
                "models": [
                    {"name": "other", "digest": "wrong"},
                    {"name": "qwen3:8b", "digest": "abc", "context_length": 4096},
                ]
            },
        )

    transport = httpx.MockTransport(handle)
    assert ollama_info(CONFIG, transport=transport)["model_digest"] == "abc"
    assert ollama_info(CONFIG, after_run=True, transport=transport)["context_length"] == 4096
    assert "WARNING: Ollama context is 4096 tokens" in capsys.readouterr().out


def test_compatible_server_404():
    result = ollama_info(CONFIG, transport=httpx.MockTransport(lambda r: httpx.Response(404)))
    assert result == {"model_digest": None, "context_length": None}


def test_unreachable():
    def handle(request):
        raise httpx.ConnectError("offline", request=request)

    with pytest.raises(ValueError, match="Cannot reach the model server.*Is Ollama running"):
        ollama_info(CONFIG, transport=httpx.MockTransport(handle))


def test_metadata_http_error_is_clear():
    with pytest.raises(ValueError, match="metadata request failed.*HTTP 500"):
        ollama_info(CONFIG, transport=httpx.MockTransport(lambda r: httpx.Response(500)))
