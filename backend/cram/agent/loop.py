"""The agent loop. M0: bare chat, no tools.

Streams the model's response token-by-token. M1 will add tool dispatch
+ permission gates. M2+ will add RAG context.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from .providers.base import BaseProvider, Message


log = logging.getLogger(__name__)


@dataclass
class ChatRequest:
    session_id: str
    user_message: str
    history: list[Message] = field(default_factory=list)


@dataclass
class StreamEvent:
    """Events the TUI / IPC layer consume."""

    type: str  # "delta" | "done" | "error"
    content: str = ""


class AgentLoop:
    def __init__(self, provider: BaseProvider, system_prompt: str, max_tokens: int = 2048, temperature: float = 0.3) -> None:
        self.provider = provider
        self.system_prompt = system_prompt
        self.max_tokens = max_tokens
        self.temperature = temperature

    async def chat(self, req: ChatRequest) -> AsyncIterator[StreamEvent]:
        messages: list[Message] = [Message("system", self.system_prompt)]
        messages.extend(req.history)
        messages.append(Message("user", req.user_message))

        try:
            async for chunk in self.provider.stream_chat(
                messages,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
            ):
                yield StreamEvent(type="delta", content=chunk)
            yield StreamEvent(type="done")
        except Exception as e:
            log.exception("chat failed")
            yield StreamEvent(type="error", content=str(e))
