"""Configuration loading needs no server or credentials."""

from dataclasses import asdict

import pytest

from benchagent.config import RunConfig, load_config


@pytest.mark.parametrize("size", ["4b", "8b"])
def test_shipped_configs_and_defaults(size):
    config = load_config(f"configs/ollama-qwen3-{size}.toml")
    # D-007: both qwen3 presets need room for <think> reasoning.
    overrides = {"max_tokens": 8192, "timeout_s": 600.0}
    assert config == RunConfig("http://localhost:11434/v1", f"qwen3:{size}", **overrides)
    assert config.temperature == 0.0
    assert config.seed == 0
    assert RunConfig("unused", "unused").max_tokens == 1024
    assert RunConfig("unused", "unused").timeout_s == 120.0
    assert config.max_steps == 15
    assert config.api_key_env is None


def test_all_settings_round_trip(tmp_path):
    path = tmp_path / "run.toml"
    values = dict(
        base_url="https://llm.invalid/v1",
        model="test",
        api_key_env="TEST_KEY",
        temperature=0.5,
        seed=42,
        max_tokens=2000,
        timeout_s=3.0,
        max_steps=8,
    )
    path.write_text("\n".join(f"{key} = {value!r}" for key, value in values.items()))
    assert asdict(load_config(path)) == values


def test_unknown_keys_raise_clear_error(tmp_path):
    path = tmp_path / "run.toml"
    path.write_text('base_url = "http://localhost"\nmodel = "test"\nmax_token = 5\n')
    with pytest.raises(ValueError, match="Unknown config keys: max_token"):
        load_config(path)


def test_missing_required_keys(tmp_path):
    path = tmp_path / "run.toml"
    path.write_text('model = "test"\n')
    with pytest.raises(ValueError, match="Missing required config keys: base_url"):
        load_config(path)
