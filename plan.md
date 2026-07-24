# cram Project Plan

`cram` is a local AI assistant for students and researchers. It runs in your terminal, works with your files, and uses whatever AI model you already have access to—no extra subscription required.

The core idea: point it at a folder of lecture notes and PDFs, and it becomes a study partner that can search your material, answer questions with citations, draft assignments grounded in your sources, and handle the documentation you've been putting off—lab reports, literature reviews, project docs, note consolidation. It also manages your deadlines through Google Calendar and Drive.

## Current Status
**Phase:** M0 complete — basic chat loop working.
**Next Immediate Goal:** M1 (split into M1a persistence → M1b tools). See §5 below.

---

## 1. Stack (Locked-in Proposal)

The architecture splits into a lightweight terminal frontend and a Python backend. The frontend stays fast and responsive; the backend handles the heavy lifting—AI inference, document parsing, embedding generation, and tool execution.

| Layer | Pick | Why |
| :--- | :--- | :--- |
| **Agent Core** | Python 3.11+ | RAG/ingest ecosystem is unbeatable |
| **Terminal UI** | Node/bun + Ink (TS) | Fast, reactive, instant startup |
| **Local LLM** | Ollama (qwen2.5-7b-instruct as default, llama-3.1-8b as alt) | Fits 8GB ceiling, MIT/Apache licensed |
| **Cloud LLM** | OpenAI-compatible API (OpenAI, Groq, Together, OpenRouter, Ollama Cloud) | One client, all providers |
| **Embeddings** | all-MiniLM-L6-v2 (sentence-transformers) | 80MB, CPU-only |
| **Vector Store** | LanceDB | Embedded, file-based, no server to run |
| **Knowledge Ingest** | Markdown parser + Docling for PDFs | Supports Obsidian vaults, plain markdown, academic PDFs with tables/layout |
| **Integrations** | Plugin system (MCP-compatible) | Google APIs, web search, etc. as plugins—keeps the core lean |
| **Session Store** | SQLite (per-machine) | Conversations + long-term memory, all local |
| **Inter-process** | stdio JSON-RPC (event-based) | UI just renders events from the backend |

## 2. Workspaces & Permissions ("Middle Autonomy")

A core philosophy of `cram` is **"Middle Autonomy."** The agent can reason and plan independently, but it pauses for your approval before doing anything sensitive—writing files, running commands, or touching your Google account.

Permissions are scoped to **Workspaces**. A workspace is a folder that represents a context you're working in—a course, a research project, a semester. Within a workspace, the agent can freely read and search your files. Outside of it, it asks first.

| Action | Behavior |
| :--- | :--- |
| **Read files inside workspace** | `AUTO` |
| **Write files inside workspace** | `AUTO` + logged |
| **Read/write outside workspace** | `ASK` |
| **Google Drive / Calendar** | `ASK` (preview + confirm) |
| **Shell commands** | `ASK` (show full command) |
| **Index a new folder** | `ASK` once, then remember |

Every tool implements a predictable interface: *What will it do? What permission does it need? Can I preview the result before it runs?*

## 3. Architecture & Repo Structure

The agent uses a **Hybrid Planning** approach. The LLM decides *what* it wants to do (search notes, write a file, create a calendar event). The local Python runtime decides *how*—checking permissions, executing tools, handling errors and cancellation.

The UI is deliberately "dumb." It receives an event stream from the backend and renders it. This keeps the terminal responsive even when the backend is doing heavy work like embedding a folder of PDFs.

```text
cram/
├── backend/
│   ├── agent/
│   │   ├── runtime.py           # execution engine & event bus
│   │   ├── planner.py           # LLM reasoning & plan generation
│   │   ├── tools/               # tool registry
│   │   │   ├── filesystem.py
│   │   │   ├── shell.py
│   │   │   └── memory.py
│   │   ├── providers/           # LLM provider abstraction
│   │   │   ├── base.py
│   │   │   └── openai_compat.py
│   │   └── permissions.py       # workspace autonomy policy
│   ├── plugins/                 # integration layer
│   │   ├── google_workspace/
│   │   └── web_search/
│   ├── knowledge/               # document indexing & search
│   │   ├── parser.py            # markdown, PDF (docling)
│   │   └── store.py             # lancedb vector store
│   ├── session/
│   │   └── sqlite_store.py
│   ├── config.py
│   └── server.py                # stdio JSON-RPC entrypoint
├── tui/
│   ├── src/
│   │   ├── app.tsx
│   │   ├── components/
│   │   │   ├── EventRenderer.tsx
│   │   │   ├── Chat.tsx
│   │   │   └── PermissionPrompt.tsx
│   │   └── client.ts            # JSON-RPC over stdio
│   └── package.json
├── config.example.yaml
├── README.md
└── LICENSE
```

## 4. Build Milestones

The project is built iteratively. Each milestone produces something usable and demo-able, prioritizing the workflows that matter most to students and researchers.

- [x] **M0: Scaffold + provider abstraction + minimal chat**
  *Demo: "type a message, get a response, see token stream"*

- [ ] **M1: Persistence + tool registry + first tool (web search)**
  Split into two PRs (M1a → M1b). See §5 below.
  *Demo (M1a): "create sessions, switch between them, history persists across restarts"*
  *Demo (M1b): "ask about current events, watch the agent call web_search, get a cited answer"*

- [ ] **M2: Knowledge engine — index notes & PDFs, semantic search, citations**
  *Demo: "point it at your Operating Systems folder, ask 'what did prof say about page faults', get a cited answer"*
  This is the milestone that makes the tool genuinely useful for studying.

- [ ] **M3: Writing & documentation helpers**
  *Demo: "drop a lab brief in, get a formatted lab report with methodology, results, and citations from your indexed notes"*
  This covers the full spectrum of tedious knowledge work:
  - Assignment drafting (brief → outline → draft → refine)
  - Lab reports (data + experiment notes → formatted report)
  - Literature reviews & annotated bibliographies
  - Project documentation (READMEs, design docs, meeting notes)
  - End-of-semester note consolidation ("summarize my notes for the final, by topic")

- [ ] **M4: Google Workspace — Drive + Calendar (via plugins)**
  *Demo: "upload my draft to Drive, add the submission deadline to my calendar" — with approval*

- [ ] **M5: Polish — command palette, plan-mode UI, config UI, search & tags**
  *Demo: Full cohesive AI workspace experience*

## 5. M1 — Persistence + Tools (detailed)

### Decisions

- **Web search backend**: DuckDuckGo HTML scrape (no key, no JSON API). Cache results in SQLite with 5-min TTL. Graceful rate-limit handling.
- **Permission model**: All read-only tools (`web_search`, future `rag_search`) are `auto`. They run without prompting. The TUI still *renders* a `tool_call` line so the user can see what fired. `ask` is reserved for write actions (file write, calendar create, etc.) per the Middle Autonomy policy — those are not in this milestone.
- **Sessions**: Full sidebar in M1 (not slash-command-only). Persistent sidebar showing session list, active session highlighted, `n` to create new, `←/→` or `↑/↓` to switch.
- **Ship as two PRs**: PR1 (M1a) = persistence, PR2 (M1b) = tools + `web_search`.

### PR 1 — Persistence (sessions, history, sidebar)

**Goals**: every chat persists across restarts. Multiple named sessions. Agent remembers the conversation within a session.

**Backend changes**

- `backend/cram/session/store.py` (new) — `SessionStore` class over SQLite at `paths.sessions_dir / "sessions.db"`.
  - Schema:
    - `sessions(id TEXT PK, created_at REAL, updated_at REAL, title TEXT)`
    - `messages(id INTEGER PK AUTOINCREMENT, session_id TEXT FK, role TEXT, content TEXT, tool_calls_json TEXT NULL, tool_call_id TEXT NULL, created_at REAL)`
  - API: `create() -> id`, `list() -> list[SessionMeta]`, `get(sid)`, `rename(sid, title)`, `get_messages(sid) -> list[Message]`, `append(sid, Message)`, `delete(sid)`.
  - Sync API; wrap calls in `asyncio.to_thread` from the agent loop.
  - Auto-title: on first user message, take first ~50 chars as title (fall back to "New session" if empty).
- `backend/cram/agent/loop.py` — `AgentLoop` takes `session_store: SessionStore`; `chat(req)`:
  1. Load history via `store.get_messages(req.session_id)`.
  2. Append `Message("user", req.user_message)`.
  3. Persist the user message *before* the model call (crash safety).
  4. Build LLM payload = `[system] + messages`.
  5. Stream, buffer content deltas.
  6. On `done`: persist one assistant `Message` with the full content.
- `backend/cram/server.py` — new RPC methods:
  - `sessions.list` → `[{id, title, updated_at, message_count}]`
  - `sessions.create` → `{id, title: "New session"}`
  - `sessions.set_active` (params: `id`) → `{ok: true}`
  - `sessions.delete` (params: `id`) → `{ok: true}`
  - `sessions.rename` (params: `id`, `title`) → `{ok: true}`
- Remove the hard-coded `history=[]` from `_handle_chat`; pass `session_id` to `AgentLoop.chat`.

**TUI changes**

- `tui/src/state/sessions.ts` (new) — wraps RPC, holds `activeId`, `sessions[]`, `messages[]`.
- `tui/src/components/Sidebar.tsx` (new) — left column, 24 chars wide. Lists sessions; `▸` marker on active. `n` creates, `d` deletes (with confirm), `r` renames inline, `↑/↓` navigates, `Enter` activates.
- `tui/src/app.tsx` — restructure to two-column flex:
  ```
  ┌─────────────────┬────────────────────────────────────────────┐
  │ sessions        │ cram · model · status                      │
  │ ▸ OS            ├────────────────────────────────────────────┤
  │   thesis        │                                            │
  │   blog draft    │   you: …                                    │
  │                 │   cram: …                                   │
  │                 │                                            │
  │                 ├────────────────────────────────────────────┤
  │                 │ > type a message…                           │
  └─────────────────┴────────────────────────────────────────────┘
  ```
- On boot: `client.sessions.list()`, `client.sessions.getMessages(activeId)`.
- On submit: `client.chat(activeId, message)` — replaces hard-coded `"default"`.
- Persist `activeId` to `~/.local/share/cram/active_session` so restart resumes.

**Tests**

- `tests/test_session_store.py`: round-trip create/append/list/get, rename, delete (`tmp_path` SQLite).
- Existing `tests/test_smoke.py` doesn't touch sessions — no change.

**Acceptance**

- Create three sessions ("OS", "thesis", "blog"), chat in each, restart TUI → all three still there, switching loads the right history, active session is the last one used.
- Crash mid-response: on restart, the user message is persisted, the assistant message is either empty or partial. (Acceptable for M1; "true resumable streaming" is a polish item.)

---

### PR 2 — Tool registry + `web_search` (DDG HTML)

**Goals**: agent can call tools. First tool is `web_search` via DuckDuckGo HTML. Tool calls are visible in the TUI but auto-approved (no prompts). Add `rag_search` in M2 with a one-line tool registration; the plumbing is generic.

**Protocol surface (backend ↔ TUI)**

- New `chat.event` types (additive; TUI ignores unknown):
  - `tool_call`   → `{name, args, requires_permission}`
  - `tool_result` → `{name, ok, preview}`
- New JSON-RPC method (implemented but unexercised in this PR; future `ask` tools will use it):
  - `permission.response` (params: `id`, `decision: "allow"|"deny"`) → `{ok: true}`

**Provider changes (`openai_compat.py`)**

- New types in `base.py`:
  - `ToolCall(id, name, arguments)` (arguments is the JSON string, possibly incomplete mid-stream).
  - `Message` gains `tool_calls: list[ToolCall] | None` and `tool_call_id: str | None`.
  - `StreamChunk` union: `{"type": "content", "text": "..."} | {"type": "tool_call_delta", "call": ToolCall}`.
- `stream_chat` reassembles streamed tool-call deltas by `index` and `id`. Do **not** parse `arguments` mid-stream — collect the string verbatim, parse once at end.
- Pass `tools=[…definitions…]` and `tool_choice="auto"` to the API.

**Agent loop with tools**

- New constructor params: `tool_registry: ToolRegistry`, `max_iterations: int = 8`.
- Pseudocode:
  ```
  for iteration in range(max_iterations):
      assistant_content = ""
      tool_calls = []
      async for chunk in provider.stream_chat(messages, tools=registry.definitions()):
          if chunk.type == "content":   yield StreamEvent("delta", chunk.text); assistant_content += chunk.text
          elif chunk.type == "tool_call_delta": tool_calls.append_or_merge(chunk.call)

      messages.append(Message("assistant", assistant_content, tool_calls=tool_calls))
      store.append(sid, messages[-1])

      if not tool_calls: yield StreamEvent("done"); return

      for call in tool_calls:
          yield StreamEvent("tool_call", args={...})
          if tool.permission == "ask" and (await permission_gate.check(call.name)) == "ask":
              decision = await _await_permission(call)   # resolves via permission.response RPC
              if decision == "deny":
                  messages.append(Message("tool", "user denied", tool_call_id=call.id))
                  store.append(sid, messages[-1]); continue
          try:
              result = await tool.run(call.arguments)
              yield StreamEvent("tool_result", args={"ok": True, "preview": ...})
              messages.append(Message("tool", json.dumps(result), tool_call_id=call.id, name=call.name))
          except Exception as e:
              yield StreamEvent("tool_result", args={"ok": False, "preview": str(e)})
              messages.append(Message("tool", json.dumps({"ok": False, "error": str(e)}), tool_call_id=call.id, name=call.name))
          store.append(sid, messages[-1])
  # loop back to call model again with new tool messages
  ```
- `max_iterations=8` is a hard cap to prevent infinite loops.

**Permission gate** (`backend/cram/agent/permissions.py`, new)

- `PermissionGate.check(tool_name) -> "auto" | "ask"`.
- Reads `cfg.permissions.auto_approve` / `ask_each_time`.
- Unlisted tools default to `ask` (fail closed).
- The `ask` path uses an `asyncio.Future` registry in `server.py`, resolved by the new `permission.response` RPC. **Implemented but unexercised in PR2** — `web_search` is `auto`.

**Tool registry** (`backend/cram/agent/tools/registry.py`, new)

- `Tool(name, description, parameters, permission, run: Callable[[dict], Awaitable[dict]])`.
- `ToolRegistry.register`, `.get`, `.definitions() -> list[dict]` (OpenAI `tools` payload).
- Built-ins registered by `server.py` at startup based on `cfg.tools.*.enabled`.

**`web_search` tool** (`backend/cram/agent/tools/web_search.py`, new)

- Config:
  ```yaml
  tools:
    web_search:
      enabled: true
      cache_ttl_s: 300
      max_results: 5
      timeout_s: 10
      user_agent: "cram/0.1 (https://github.com/youruser/cram)"
  ```
- Implementation: `httpx.AsyncClient.get("https://html.duckduckgo.com/html/", params={"q": query}, headers={"User-Agent": ua}, timeout=10)`.
- Parse with stdlib `html.parser.HTMLParser` for `<a class="result__a" href="…">title</a>` and `<a class="result__snippet">snippet</a>`. Fragile by nature; on parse failure return `{"ok": False, "error": "parse failed"}` and let the model degrade.
- Cache: `sha256(query)` keyed, stored in a new `tool_cache(key TEXT PK, value_json TEXT, expires_at REAL)` table in the same SQLite file.
- Rate limit: catch `httpx.HTTPStatusError(429)`, return `{"ok": False, "error": "rate limited", "retry_after_s": <header>}`.
- Tool definition:
  ```json
  {
    "name": "web_search",
    "description": "Search the public web. Returns a JSON list of {title, url, snippet}.",
    "parameters": {
      "type": "object",
      "properties": {"query": {"type": "string"}},
      "required": ["query"]
    }
  }
  ```
- Permission: `"auto"`. TUI renders the call inline (no modal).

**TUI changes**

- `tui/src/components/ToolCallLine.tsx` (new) — single-line renderer: `↳ web_search({"query":"os page replacement"})` in dim cyan, then `  → 3 results` in dim green when result arrives. Inline above the assistant message they belong to.
- `tui/src/app.tsx` — handle the two new `chat.event` types; push `ToolCallLine` into the message stream with a placeholder, fill on `tool_result`.
- `tui/src/client.ts` — surface `sessions.*` methods and `permission.response` (for future use).

**Tests**

- `tests/test_tool_registry.py` — register two fake tools, verify `definitions()` shape, `get()` lookup.
- `tests/test_web_search.py` — mock `httpx` to return canned HTML, assert parsed count and shape. Cover cache hit / miss / expired.
- `tests/test_agent_loop_tools.py` — mock provider to emit one `tool_call` chunk, assert the loop calls the tool, appends a `tool` message, continues the iteration. Assert `max_iterations` enforced.
- `tests/test_permissions.py` — `_await_permission` with a fake future resolves correctly.

**Acceptance**

- "What is the latest stable Python version?" → agent calls `web_search("latest stable Python version")` → renders `↳ web_search(...)` then `→ 3 results` in the chat → assistant message cites the URLs.
- DDG rate-limits the test user → agent sees `ok: False`, falls back to its prior knowledge, UI says "search failed, here's what I know…".
- Repeat the same query twice → second call hits cache, no DDG request (verified with a counter in the test).
- `web_search` never prompts the user.

---

### File-by-file diff summary

**New files**:
- `backend/cram/session/store.py`
- `backend/cram/agent/tools/__init__.py` (already exists, populate)
- `backend/cram/agent/tools/registry.py`
- `backend/cram/agent/tools/web_search.py`
- `backend/cram/agent/permissions.py`
- `backend/tests/test_session_store.py`
- `backend/tests/test_tool_registry.py`
- `backend/tests/test_web_search.py`
- `backend/tests/test_agent_loop_tools.py`
- `backend/tests/test_permissions.py`
- `tui/src/state/sessions.ts`
- `tui/src/components/Sidebar.tsx`
- `tui/src/components/ToolCallLine.tsx`

**Modified files**:
- `backend/cram/agent/loop.py` — history load, persist, tool loop
- `backend/cram/agent/providers/base.py` — `Message` gains `tool_calls`/`tool_call_id`; new `ToolCall` and `StreamChunk` types
- `backend/cram/agent/providers/openai_compat.py` — assemble streamed tool calls, pass `tools=`
- `backend/cram/server.py` — new RPC methods, wire `ToolRegistry`, `PermissionGate`, `SessionStore`
- `backend/cram/config.py` — new `tools:` section
- `config.example.yaml` — document `tools.web_search` block
- `tui/src/client.ts` — `sessions.*` methods, `permission.response` method, surface new `chat.event` types
- `tui/src/app.tsx` — two-column layout, session state, new event handlers
- `AGENTS.md` — append PR1 and PR2 entries to changelog

### Risks & mitigations

- **DDG HTML breakage** — parser is fragile. Mitigation: structured error to the model, never crash the agent loop. Snapshot-HTML parser test.
- **OpenAI streaming tool-call reassembly** — easy to get wrong. Mitigation: don't parse `arguments` mid-stream; collect the string verbatim, parse once at end. Pass `tool_calls` as-is to the model on the next turn.
- **Auto-title from first user message** could be empty/weird. Mitigation: fall back to "New session"; never error.
- **SessionStore is sync SQLite** — wrap calls in `asyncio.to_thread`. Single-writer, no contention.
- **Sidebar width** — fixed 24 cols too narrow for long titles. Mitigation: truncate with ellipsis.
- **Permission gate unused in PR2** — risk of rot. Mitigation: unit test the `_await_permission` path with a fake future.

### Non-goals for this milestone

- File-system tools (`read_file`, `write_file`). M2.
- RAG (`rag_search` tool). M2.
- Google Drive / Calendar. M4.
- Resumable mid-stream crashes. M1 trade-off.
- Sessions sidebar polish (search, tags, color labels). M5.
