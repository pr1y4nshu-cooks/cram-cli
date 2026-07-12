"""JSON-RPC 2.0 server over stdio. The TUI talks to us through this.

Wire format:
    stdin:  one JSON object per line: {"jsonrpc":"2.0","id":N,"method":"...","params":{...}}
    stdout: one JSON object per line. Responses carry `id`; events/notifications omit it.

This keeps the protocol dead simple to debug (you can pipe a request by hand)
and the same wire format can be wrapped in a unix socket / websocket later.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from typing import Any

from .agent.loop import AgentLoop, ChatRequest, StreamEvent
from .agent.providers.factory import make_provider
from .config import load_config


log = logging.getLogger("cram.server")


def _emit(obj: dict) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _err(id_: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": id_, "error": {"code": code, "message": message}}


def _ok(id_: Any, result: Any) -> dict:
    return {"jsonrpc": "2.0", "id": id_, "result": result}


async def _handle_chat(params: dict, loop: AgentLoop) -> AsyncIterator[dict]:
    req = ChatRequest(
        session_id=params.get("session_id", "default"),
        user_message=params["message"],
        history=[],  # M1 will load from session store
    )
    async for ev in loop.chat(req):
        yield {
            "jsonrpc": "2.0",
            "method": "chat.event",
            "params": {"type": ev.type, "content": ev.content},
        }



async def serve() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = load_config()
    provider = make_provider(cfg.provider)
    loop = AgentLoop(
        provider=provider,
        system_prompt=cfg.agent.system_prompt,
        max_tokens=cfg.agent.max_tokens,
        temperature=cfg.agent.temperature,
    )

    # Bind `loop` into the METHODS closures.
    async def _chat_dispatch(params: dict) -> AsyncIterator[dict]:
        async for ev in _handle_chat(params, loop):
            yield ev

    def _get_config(params: dict) -> dict:
        return {
            "model": loop.provider.config.model,
            "base_url": loop.provider.config.base_url,
            "provider": loop.provider.config.name,
        }

    readers = {"ping": lambda params: {"pong": True}, "config.get": _get_config}

    log.info("backend ready; provider=%s model=%s", cfg.provider.name, cfg.provider.model)
    _emit({"jsonrpc": "2.0", "method": "ready", "params": {"version": "0.1.0"}})

    while True:
        line = await asyncio.get_event_loop().run_in_executor(None, sys.stdin.readline)
        if not line:
            log.info("stdin closed; shutting down")
            return
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as e:
            _emit(_err(None, -32700, f"parse error: {e}"))
            continue

        id_ = msg.get("id")
        method = msg.get("method")
        params = msg.get("params") or {}

        if method == "chat":
            # Streaming — emit each event as its own line, then a final response with id.
            try:
                async for ev in _handle_chat(params, loop):
                    _emit(ev)
                _emit(_ok(id_, {"ok": True}))
            except KeyError as e:
                _emit(_err(id_, -32602, f"missing param: {e}"))
            except Exception as e:
                _emit(_err(id_, -32603, str(e)))
            continue

        handler = readers.get(method)
        if handler is None:
            _emit(_err(id_, -32601, f"unknown method: {method!r}"))
            continue
        try:
            result = handler(params)
            _emit(_ok(id_, result))
        except Exception as e:
            _emit(_err(id_, -32603, str(e)))


def main() -> None:
    p = argparse.ArgumentParser(prog="cram-server")
    p.add_argument("--config", help="path to config.yaml (overrides CRAM_CONFIG)")
    p.add_argument("--smoke", action="store_true", help="send a single chat request then exit (for tests)")
    p.add_argument("--smoke-message", default="reply with the single word: ok")
    args = p.parse_args()

    if args.config:
        import os
        os.environ["CRAM_CONFIG"] = args.config

    if args.smoke:
        # Synchronous smoke test: one chat, then exit.
        asyncio.run(_smoke(args.smoke_message))
        return

    asyncio.run(serve())


async def _smoke(message: str) -> None:
    cfg = load_config()
    provider = make_provider(cfg.provider)
    loop = AgentLoop(
        provider=provider,
        system_prompt=cfg.agent.system_prompt,
        max_tokens=cfg.agent.max_tokens,
        temperature=cfg.agent.temperature,
    )
    req = ChatRequest(session_id="smoke", user_message=message)
    sys.stdout.write("[smoke] response: ")
    async for ev in loop.chat(req):
        if ev.type == "delta":
            sys.stdout.write(ev.content)
            sys.stdout.flush()
        elif ev.type == "error":
            sys.stdout.write(f"\n[smoke] error: {ev.content}\n")
            sys.exit(1)
    sys.stdout.write("\n[smoke] done\n")


if __name__ == "__main__":
    main()
