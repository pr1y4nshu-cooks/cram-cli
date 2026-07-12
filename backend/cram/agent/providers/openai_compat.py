"""OpenAI-compatible provider. Covers Ollama Cloud, local Ollama, OpenAI, Together, OpenRouter, etc.

Ollama exposes an OpenAI-compatible endpoint at /v1, so a single client
implementation handles every BYOK choice the user might make.
"""

from __future__ import annotations

import os

from .base import BaseProvider, Message, ProviderConfig, ProviderError


class OpenAICompatProvider(BaseProvider):
    """Streams chat completions from any OpenAI-compatible HTTP API."""

    def __init__(self, config: ProviderConfig) -> None:
        super().__init__(config)
        # Resolve ${ENV_VAR} placeholders in api_key.
        if config.api_key.startswith("${") and config.api_key.endswith("}"):
            env_name = config.api_key[2:-1]
            resolved = os.environ.get(env_name, "")
            if not resolved:
                raise ProviderError(
                    f"env var {env_name!r} is not set (referenced by provider {config.name!r})"
                )
            config.api_key = resolved

        try:
            from openai import AsyncOpenAI  # type: ignore
        except ImportError as e:  # pragma: no cover
            raise ProviderError(
                "openai package not installed — `pip install openai` in the backend venv"
            ) from e

        self._client = AsyncOpenAI(
            api_key=config.api_key,
            base_url=config.base_url,
        )

    async def stream_chat(
        self,
        messages: list[Message],
        *,
        max_tokens: int = 2048,
        temperature: float = 0.3,
    ):
        payload = [
            {"role": m.role, "content": m.content, **({"name": m.name} if m.name else {})}
            for m in messages
        ]
        try:
            stream = await self._client.chat.completions.create(
                model=self.config.model,
                messages=payload,
                max_tokens=max_tokens,
                temperature=temperature,
                stream=True,
            )
        except Exception as e:
            raise ProviderError(f"{self.config.name} request failed: {e}") from e

        async for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            if delta and delta.content:
                yield delta.content
