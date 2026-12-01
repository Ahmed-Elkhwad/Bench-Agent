"""Run settings loaded from a flat TOML file."""

import tomllib
from dataclasses import dataclass, fields
from pathlib import Path


@dataclass
class RunConfig:
    base_url: str
    model: str
    api_key_env: str | None = None
    temperature: float = 0.0
    seed: int = 0
    max_tokens: int = 1024
    timeout_s: float = 120.0
    max_steps: int = 15
    think: bool | None = None


def load_config(path: str | Path) -> RunConfig:
    """Read run settings, rejecting misspelled or unsupported keys."""
    with Path(path).open("rb") as source:
        values = tomllib.load(source)
    unknown = values.keys() - {field.name for field in fields(RunConfig)}
    if unknown:
        raise ValueError(f"Unknown config keys: {', '.join(sorted(unknown))}")
    missing = {"base_url", "model"} - values.keys()
    if missing:
        raise ValueError(f"Missing required config keys: {', '.join(sorted(missing))}")
    return RunConfig(**values)
