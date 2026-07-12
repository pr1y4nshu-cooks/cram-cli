"""Basic smoke tests for M0 — no network, no real LLM calls."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

from cram.config import find_config, load_config
from cram.agent.providers.base import Message, ProviderConfig
from cram.agent.providers.openai_compat import OpenAICompatProvider


def test_find_config_explicit(tmp_path: Path):
    cfg = tmp_path / "c.yaml"
    cfg.write_text("provider:\n  name: ollama_cloud\n  model: m\n  base_url: u\n  api_key: k\n")
    assert find_config(cfg) == cfg


def test_load_config_minimal(tmp_path: Path):
    cfg = tmp_path / "c.yaml"
    cfg.write_text(
        """
provider:
  name: ollama_cloud
  model: qwen2.5:7b-instruct
  base_url: https://ollama.com/v1
  api_key: ${MISSING_TEST_KEY}
agent:
  max_tokens: 512
  temperature: 0.1
"""
    )
    os.environ["MISSING_TEST_KEY"] = "fake"
    app = load_config(cfg)
    assert app.provider.name == "ollama_cloud"
    assert app.agent.max_tokens == 512
    assert app.agent.temperature == 0.1
    assert app.paths.data_dir.is_dir()


def test_provider_env_var_resolution(monkeypatch):
    monkeypatch.setenv("FOO_KEY", "abc123")
    p = OpenAICompatProvider(
        ProviderConfig(
            name="ollama_cloud",
            model="m",
            base_url="https://example.invalid/v1",
            api_key="${FOO_KEY}",
        )
    )
    assert p.config.api_key == "abc123"


def test_provider_env_var_missing(monkeypatch):
    monkeypatch.delenv("NOPE_KEY", raising=False)
    with pytest.raises(Exception) as ei:
        OpenAICompatProvider(
            ProviderConfig(
                name="ollama_cloud",
                model="m",
                base_url="https://example.invalid/v1",
                api_key="${NOPE_KEY}",
            )
        )
    assert "NOPE_KEY" in str(ei.value)


def test_messages_payload():
    msgs = [Message("system", "you are qol"), Message("user", "hi")]
    payload = [
        {"role": m.role, "content": m.content, **({"name": m.name} if m.name else {})}
        for m in msgs
    ]
    assert payload == [
        {"role": "system", "content": "you are qol"},
        {"role": "user", "content": "hi"},
    ]
