# cram Project Plan

`cram` is a local AI assistant for students and researchers. It runs in your terminal, works with your files, and uses whatever AI model you already have access to—no extra subscription required.

The core idea: point it at a folder of lecture notes and PDFs, and it becomes a study partner that can search your material, answer questions with citations, draft assignments grounded in your sources, and handle the documentation you've been putting off—lab reports, literature reviews, project docs, note consolidation. It also manages your deadlines through Google Calendar and Drive.

## Current Status
**Phase:** M0 complete — basic chat loop working.
**Next Immediate Goal:** Build the tool registry with workspace permissions and session persistence (M1), then immediately move to the knowledge engine (M2).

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

- [ ] **M1: Tool registry + workspace permissions + sessions + cancellation**
  *Demo: "ask agent to find files in a workspace, watch the approval flow, hit Ctrl+C to cancel"*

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

- [ ] **M5: Polish — command palette, sessions sidebar, plan-mode UI, config UI**
  *Demo: Full cohesive AI workspace experience*
