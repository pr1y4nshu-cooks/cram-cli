# AGENTS.md

> Living document for coding agents working on `cram`.
> Read this first. Update it whenever you make a non-trivial change.

## What is cram?

A local AI study partner that runs in the terminal. Bring-your-own-model
(OpenAI-compatible: Ollama Cloud, Groq, OpenAI, etc.). Point it at a folder
of lecture notes / PDFs, ask questions, get cited answers; draft assignments
grounded in your sources; push to Google Drive/Calendar with explicit approval.

Tagline from `README.md`: *"Your AI study partner that lives in the terminal.
Bring your own model. Keep your money."*

## Architecture (one paragraph)

Node/Ink TUI in `tui/` spawns a Python backend as a child process and talks
to it over **stdio JSON-RPC**. The UI is "dumb" — it just renders an event
stream. The Python backend in `backend/cram/` owns the agent loop, providers,
tool registry, knowledge engine, session store, and integrations. This split
keeps the terminal snappy while the backend does heavy work (PDF parsing,
embeddings, LLM calls).

## Repo layout

```
cram-cli/
├── run.sh                 # one-shot dev runner (creates venv, installs tui deps, execs tui)
├── config.example.yaml    # template → copied to ~/.config/cram/config.yaml on first run
├── .env                   # API keys (gitignored in real use; this one is checked in for dev)
├── backend/
│   ├── pyproject.toml     # installed as `cram[dev]` (editable) into backend/.venv
│   ├── cram/
│   │   ├── server.py      # stdio JSON-RPC entrypoint (`python -m cram.server`)
│   │   ├── config.py
│   │   ├── agent/
│   │   │   ├── loop.py            # agent loop / event bus
│   │   │   ├── providers/         # base, openai_compat, factory
│   │   │   └── tools/             # tool registry (empty placeholder for M1)
│   │   ├── ingest/                # document parsing (M2)
│   │   ├── rag/                   # retrieval / vector store (M2)
│   │   ├── session/               # SQLite session store (M1)
│   │   └── integrations/google/   # Drive + Calendar (M4)
│   └── tests/test_smoke.py
└── tui/
    ├── package.json       # `cram-tui`, deps: ink, react, tsx
    ├── tsconfig.json
    └── src/
        ├── app.tsx        # Ink entrypoint
        └── client.ts      # BackendClient: spawns python, JSON-RPC over stdio
```

## Milestones (from `plan.md`)

- [x] **M0** — scaffold + provider abstraction + minimal chat. *Done.*
- [ ] **M1a** — sessions + history persistence + sidebar UI. (PR 1 of M1.)
- [ ] **M1b** — tool registry + `web_search` (DDG HTML). (PR 2 of M1.)
- [ ] **M2** — knowledge engine: index notes/PDFs, semantic search, citations.
- [ ] **M3** — writing helpers (lab reports, drafts, lit reviews).
- [ ] **M4** — Google Drive + Calendar plugins.
- [ ] **M5** — polish (command palette, plan-mode UI, config UI, search & tags).

See `plan.md` §5 for the M1a/M1b breakdown.

## Core philosophy: "Middle Autonomy"

The agent can reason and plan freely, but **pauses for approval** before any
sensitive action. Permissions are scoped to *workspaces* (folders = a course,
project, semester).

| Action | Behavior |
| --- | --- |
| Read files inside workspace | auto |
| Write files inside workspace | auto + logged |
| Read/write outside workspace | ask |
| Google Drive / Calendar | ask (preview + confirm) |
| Shell commands | ask (show full command) |
| Index a new folder | ask once, then remember |

Tool contract: *what will it do, what permission does it need, can the user
preview the result before it runs?* Enforced in `permissions` (see
`config.example.yaml`).

## JSON-RPC protocol (M0 surface)

Backend exposes (see `tui/src/client.ts` and `backend/cram/server.py`):

- `ping` → `{pong: true}`
- `config.get` → `{model, base_url, provider}`
- `chat` (params: `session_id`, `message`) — streams events:
  - `{method:"chat.event", params:{type:"delta", content:"..."}}` for tokens
  - `{method:"chat.event", params:{type:"done", content:""}}` on finish
  - `{method:"chat.event", params:{type:"error", content:"..."}}` on failure
  - Final RPC response with matching `id` resolves the promise.

Notifications carry `{method, params}` (no `id`). Responses carry `id` + either
`result` or `error`. Newline-delimited JSON, one message per line.

## Stack (locked-in, from `plan.md`)

- **Agent core:** Python 3.11+
- **TUI:** Node + Ink (TypeScript), run via `tsx`
- **LLM:** OpenAI-compatible (Ollama Cloud default, Groq, OpenAI, Together, OpenRouter, local Ollama)
- **Embeddings (M2):** all-MiniLM-L6-v2 (sentence-transformers, CPU)
- **Vector store (M2):** LanceDB (embedded, file-based)
- **Ingest (M2):** markdown parser + Docling for PDFs
- **Session store (M1):** SQLite, per-machine
- **IPC:** stdio JSON-RPC

## Dev workflow

```bash
./run.sh                 # creates backend/.venv on first run, copies config, installs tui deps, execs tui
```

`run.sh` flow:
1. Source `.env` if present (API keys).
2. Create `backend/.venv` + `pip install -e "backend[dev]"` if missing.
3. Copy `config.example.yaml` → `~/.config/cram/config.yaml` if missing (then exits so you can edit).
4. `npm install` in `tui/` if `node_modules` missing.
5. `cd tui && exec npx tsx src/app.tsx --config <path>` (puts `backend/.venv/bin` on PATH so `python` resolves to the venv).

Manual:
```bash
cd backend && source .venv/bin/activate && pip install -e .
cd tui && npm install && npm run dev
```

## Conventions

- **No comments in code unless asked.** (User preference.)
- **Python:** type hints, dataclasses where useful, no global state outside `config.py`.
- **TS:** strict-ish, no comments. Keep `client.ts` as the single source of truth for the JSON-RPC surface.
- **Config:** YAML at `~/.config/cram/config.yaml`. API keys via `${ENV_VAR}` interpolation in YAML, real values in `.env`.
- **Tooling:** `pyproject.toml` declares deps; no requirements.txt. TUI uses `tsx` directly (no build step in dev).

## Active issues / things to watch

- The `config.example.yaml` ships with **two provider blocks** (ollama_cloud commented-in at top, openai_compat→Groq at bottom). YAML silently takes the last one — so out of the box it uses Groq, not Ollama Cloud. This is intentional in the user's setup (Groq key is populated) but is a footgun for new clones. Consider collapsing to one active block.
- The `provider:` block's `api_key: ${OLLAMA_CLOUD_API_KEY}` line is dead config if Groq is the active provider — confusing for readers.

---

## Changelog (newest first)

### 2026-07-21 — M1 plan added to `plan.md` §5
Two-PR scope: M1a (persistence + sessions + sidebar), M1b (tool registry + `web_search` via DDG HTML, auto-permissioned, visible in UI). Decisions captured: DDG HTML scrape (with 5-min SQLite cache), full sidebar in M1, fail-closed permission gate (ask tools implemented but unexercised in M1b — read-only tools are auto), `max_iterations=8` on the tool loop. File-by-file diff list + risks + non-goals included.

### 2026-07-21 — `cram` launcher command
Added `./cram` at repo root + `tui/bin/cram` for it to delegate to. Replaces
`bash run.sh` as the dev entrypoint. Same flow (venv setup, config copy,
`npm install`, exec TUI) but invokable as a single command from anywhere via
`./cram`. `tui/bin/cram` resolves paths from its own location so it works
when invoked through the root wrapper, directly, or via a future `npm link`.
`run.sh` left in place for now; safe to delete once the new flow is stable.

### 2026-07-21 — backend venv fix
**Problem:** `./run.sh` failed with `[backend] ... ModuleNotFoundError: No module named 'cram'`.
**Cause:** `backend/.venv` existed but its `pip` shebang pointed to
`/home/ifwchai/Projects/qol-agent/backend/.venv/bin/python3` — i.e. the venv
was copied/moved from another project. `run.sh` only runs `pip install` when
`.venv` is *missing*, so the package was never installed here. `python3 -m
venv` on this machine uses Python 3.14, which is newer than the venv's
recorded `python3` version — also a smell.
**Fix:** `rm -rf backend/.venv && python3 -m venv backend/.venv && backend/.venv/bin/pip install -e "backend[dev]"`. Verified with `python -c "import cram.server"`.
**Lesson:** `run.sh` should validate the venv (e.g. check that `pip` runs and
that the venv's `python` matches the current interpreter) instead of
trusting directory existence. Worth adding as an M1 cleanup.

### 2026-07-21 — this file created
Initial `AGENTS.md` to document the project for future coding agents.
Captured: architecture, milestones, JSON-RPC surface, stack, dev workflow,
conventions, and the open issue with the shipped config template.
