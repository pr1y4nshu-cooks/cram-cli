"""Provider-agnostic chat interface."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Literal


Role = Literal["system", "user", "assistant", "tool"]


@dataclass
class Message:
    role: Role
    content: str
    name: str | None = None  # for tool messages


@dataclass
class ProviderConfig:
    name: str
    model: str
    base_url: str
    api_key: str
    extra: dict = field(default_factory=dict)


class ProviderError(RuntimeError):
    """Raised on provider-side errors (auth, rate limit, network)."""


class BaseProvider:
    """Subclasses implement stream_chat."""

    def __init__(self, config: ProviderConfig) -> None:
        self.config = config

    async def stream_chat(
        self,
        messages: list[Message],
        *,
        max_tokens: int = 2048,
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        """Yield content chunks as they arrive."""
        raise NotImplementedError
        yield ""  # pragma: no cover  (makes this an async generator for type-checkers)
