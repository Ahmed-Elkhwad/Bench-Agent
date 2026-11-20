"""Probe Ollama metadata without requiring Ollama for compatible servers."""

import os

import httpx

from benchagent.config import RunConfig

CONTEXT_WARNING = (
    "WARNING: Ollama context is {context} tokens; set "
    "OLLAMA_CONTEXT_LENGTH=16384, see docs/week3-guide.md Part 1"
)


def warn_context(context: int | None) -> None:
    if isinstance(context, (int, float)) and context < 16384:
        print(CONTEXT_WARNING.format(context=context))


def ollama_info(
    config: RunConfig,
    *,
    after_run: bool = False,
    transport: httpx.BaseTransport | None = None,
) -> dict:
    root = config.base_url.rstrip("/").removesuffix("/v1")
    endpoint = "ps" if after_run else "tags"
    key = os.environ.get(config.api_key_env) if config.api_key_env else None
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    try:
        with httpx.Client(transport=transport, timeout=config.timeout_s) as client:
            response = client.get(f"{root}/api/{endpoint}", headers=headers)
            if response.status_code == 404:
                return {"model_digest": None, "context_length": None}
            response.raise_for_status()
            models = response.json().get("models", [])
    except httpx.RequestError as exc:
        raise ValueError(f"Cannot reach the model server at {root}. Is Ollama running?") from exc
    except httpx.HTTPStatusError as exc:
        raise ValueError(
            f"Model server metadata request failed at {root}/api/{endpoint}: "
            f"HTTP {exc.response.status_code}"
        ) from exc
    name = config.model if ":" in config.model else f"{config.model}:latest"
    model = next(
        (
            m
            for m in models
            if m.get("name") in (config.model, name) or m.get("model") in (config.model, name)
        ),
        {},
    )
    context = model.get("context_length") if after_run else None
    if after_run:
        warn_context(context)
    return {"model_digest": model.get("digest"), "context_length": context}
