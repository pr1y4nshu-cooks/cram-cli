# cram

**Your AI study partner that lives in the terminal. Bring your own model. Keep your money.**

---

You know the drill. It's 2 AM, you have 40 lecture slides, a textbook PDF you definitely should have read by now, and an assignment due in 14 hours. You could paste things into ChatGPT one slide at a time like an animal. Or you could use `cram`.

Point it at a folder. It indexes everything—PDFs, slides, markdown notes, whatever. Then just *ask* it things.

> *"What did the prof say about page replacement algorithms?"*

It searches your actual notes, finds the answer, and tells you exactly where it came from. No hallucinations from the void. **Cited answers from your own material.**

Need a draft? Give it the assignment brief. It builds an outline, pulls from your indexed sources, and writes a first pass you can actually work with. Not a generic essay from the internet—a draft grounded in *your* course content.

Hate writing lab reports? Point `cram` at your data and experiment notes. It knows the format your professor wants. You get a clean first draft in seconds instead of spending an evening formatting tables and rewriting methodology sections you've written twelve times before.

## Why this exists

Every AI tool wants $20/month. Then another $20 for the "pro" version. Then another for the plugin that actually does the thing you wanted.

Meanwhile, you already have an API key. Maybe it's OpenAI. Maybe it's Groq (fast and basically free). Maybe you run Ollama locally because you're that kind of person. **You're already paying for inference. You shouldn't have to pay for the wrapper too.**

`cram` is the wrapper that doesn't charge you. Open source. MIT licensed. Runs on your machine. Uses your model. Done.

## What it does

- 📚 **Search your notes** — index lecture slides, PDFs, and markdown notes. Ask questions, get cited answers.
- ✍️ **Draft from your sources** — assignment brief in, structured draft out, grounded in your own material.
- 📝 **Kill the documentation chore** — lab reports, literature reviews, project READMEs, annotated bibliographies. Give it the context, get a clean first draft.
- 📅 **Manage your life** — add deadlines to Google Calendar, push drafts to Drive, organize files.
- 🔒 **Won't go rogue** — it proposes actions and waits for your OK before doing anything destructive. Read files? Sure, automatic. Delete something? It asks first.
- ⚡ **Stupidly fast** — it's a terminal app. Starts in milliseconds. No Electron. No browser tab eating 2GB of RAM.

## Get started

```bash
git clone https://github.com/youruser/cram.git
cd cram
bash run.sh
```

That's it. The script sets up the Python backend, installs TUI dependencies, and creates your config file. It'll tell you to drop in an API key—do that, run it again, and you're chatting.

You can put your API keys in the `.env` file in the project root:

```env
GROQ_API_KEY="your-key-here"
# or OPENAI_API_KEY, OLLAMA_CLOUD_API_KEY, etc.
```

<details>
<summary>🔧 Manual setup (you freak)</summary>

**Backend (Python):**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

**TUI (Node + Ink):**
```bash
cd tui
npm install
npm run dev
```

The TUI spawns the Python backend as a child process and talks to it over stdio. You don't need to run them separately—`run.sh` handles all of this.
</details>

## Under the hood

A TypeScript terminal UI talks to a Python backend over JSON-RPC. The UI stays snappy. The backend does the heavy lifting—AI inference, document parsing, embeddings, tool execution.

```
┌──────────────┐    stdio     ┌──────────────────┐
│  Terminal UI │ ◄──────────► │  Python Backend  │
│  (snappy TS) │              │  search, tools,  │
└──────────────┘              │  agent engine    │
                              └────────┬─────────┘
                                       │
                                       ▼
                              ┌──────────────────┐
                              │  Your AI model   │
                              │  (any provider)  │
                              └──────────────────┘
```

## Roadmap

| what | status |
|---|---|
| Chat loop + provider abstraction (use any model) | ✅ done |
| Tool system + workspace permissions + sessions | ⏳ next up |
| Knowledge engine — index your notes, search with citations | ⏳ the big one |
| Writing & documentation helpers — drafts, lab reports, lit reviews | ⏳ |
| Google Drive + Calendar integration | ⏳ |
| Full polish — command palette, sessions sidebar, the works | ⏳ |

## License

MIT — do whatever you want with it. See [LICENSE](./LICENSE).
