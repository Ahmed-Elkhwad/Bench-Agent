"""Configuration loading needs no server or credentials."""

from dataclasses import asdict, replace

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
    assert config.think is None


def test_nothink_preset_keeps_8b_budget():
    original = load_config("configs/ollama-qwen3-8b.toml")
    assert load_config("configs/ollama-qwen3-8b-nothink.toml") == replace(original, think=False)


@pytest.mark.parametrize("think", [False, True])
def test_think_setting_loads(tmp_path, think):
    path = tmp_path / "run.toml"
    path.write_text(
        f'base_url = "http://localhost"\nmodel = "test"\nthink = {str(think).lower()}\n'
    )
    assert load_config(path).think is think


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
        think=False,
    )
    path.write_text(
        "\n".join(
            f"{key} = {str(value).lower() if isinstance(value, bool) else repr(value)}"
            for key, value in values.items()
        )
    )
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
