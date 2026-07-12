"""Provider factory: maps config name -> provider class."""

from __future__ import annotations

from .base import BaseProvider, ProviderConfig
from .openai_compat import OpenAICompatProvider


_REGISTRY: dict[str, type[BaseProvider]] = {
    "ollama_cloud": OpenAICompatProvider,
    "ollama_local": OpenAICompatProvider,
    "openai_compat": OpenAICompatProvider,
    "openai": OpenAICompatProvider,
    "together": OpenAICompatProvider,
    "openrouter": OpenAICompatProvider,
}


def make_provider(config: ProviderConfig) -> BaseProvider:
    cls = _REGISTRY.get(config.name)
    if cls is None:
        raise ValueError(
            f"unknown provider {config.name!r}; known: {sorted(_REGISTRY)}"
        )
    return cls(config)
