# Day 1 Notes — AI Meeting Brief Agent

**Date:** 2026-12-15  
**Stack:** FastAPI + SQLite (SQLModel, WAL mode) + ChromaDB + Local Embeddings (`all-MiniLM-L6-v2`) + Ollama (`phi4-mini:latest`) / Gemini / OpenRouter

---

## 1. Project Overview

We are building a **platform-agnostic AI Meeting Brief Agent** (supporting both **Microsoft Teams / OneDrive / Outlook** and **Google Meet / Drive / Calendar**) as a **React + FastAPI monorepo**.

### Core Loop
1. Read saved meeting transcripts & notes (`.vtt`, `.docx`, `.md`, `.txt`) from a watched local or synced drive folder (OneDrive / Google Drive).
2. Index and embed them into a local **ChromaDB** vector store with metadata (`filename`, `project`, `speakers`, `chunk_index`).
3. Scan upcoming calendar invites (`.ics` / JSON), retrieve past context via RAG, extract **pending / unresolved action items** with citations, score meeting stakes, and synthesize a **1-page pre-meeting brief + suggested agenda**.
4. Deliver alerts before important meetings (Teams Adaptive Card / Google Chat / Pushover) and display everything in a live **React** dashboard.

### Privacy & Compute Design
- **Local Privacy Mode (Default):** `LLM_PROVIDER=ollama` + `sentence-transformers/all-MiniLM-L6-v2` keeps 100% of transcripts and embeddings on your laptop.
- **Cloud Mode (Optional Toggle):** Switch `.env` to `gemini` or `openrouter` for faster cloud runs on synthetic demo data without changing any agent code.

---

## 2. What We Built Today (File Map)

```text
ai-meeting-brief-agent/
├── .gitignore
├── .env.example
├── .env                                  # Local secrets & config (gitignored)
├── docs/
│   └── day1_notes.md                     # These notes
└── backend/
    ├── pyproject.toml                    # uv-managed Python 3.11 dependencies
    ├── sample_data/
    │   ├── phoenix_2026-12-08_sprint_sync.vtt
    │   └── atlas_2026-12-10_client_checkin.md
    ├── data/                             # Local SQLite DB & ChromaDB (gitignored)
    │   ├── app.db
    │   └── chroma/
    └── app/
        ├── config.py                     # Typed Pydantic Settings from .env
        ├── models.py                     # SQLModel table: IngestedFile
        ├── database.py                   # SQLite engine with WAL mode + session helper
        ├── main.py                       # FastAPI app, CORS, lifespan, Day 1 routes
        └── services/
            ├── llm_client.py             # Switchable Ollama / Gemini / OpenRouter client
            ├── transcript_parser.py      # .vtt / .docx / .md / .txt cleaner
            └── vector_store.py           # Deduplicated chunking, embedding, ChromaDB search
```

### Component Breakdown
- **`backend/app/config.py`**: Uses `pydantic-settings` (`BaseSettings`) to read `.env` from the repo root (or `backend/.env`) and expose resolved paths for `data/app.db`, `data/chroma`, and `sample_data`.
- **`backend/app/models.py`**: Defines the `IngestedFile` SQLModel table (`filename`, `filepath`, `file_hash`, `project`, `speakers`, `chunk_count`, `ingested_at`).
- **`backend/app/database.py`**: Configures SQLite with `check_same_thread=False` and `PRAGMA journal_mode=WAL;` via a SQLAlchemy `connect` event listener, plus `init_db()` and `get_session()`.
- **`backend/app/services/llm_client.py`**: Exposes `get_llm_client()` and `quick_chat()` using the OpenAI Python SDK against Ollama (`http://localhost:11434/v1`), Gemini's OpenAI-compatible endpoint, or OpenRouter.
- **`backend/app/services/transcript_parser.py`**: Parses Teams `.vtt` (`<v Speaker>text</v>`), `.docx`, `.md`, and `.txt` files—stripping cue indices and timestamps, inferring a `project` tag from the filename, collecting speakers, and merging consecutive turns by the same speaker.
- **`backend/app/services/vector_store.py`**: Implements `TranscriptVectorStore` with SHA-256 hash deduplication against SQLite, 800-character chunking with 120-character overlap, lazy-loaded `all-MiniLM-L6-v2` embeddings, ChromaDB `upsert`, and semantic `search()`.
- **`backend/app/main.py`**: Initializes the SQLite tables in FastAPI `lifespan`, enables CORS for `http://localhost:5173` (React/Vite on Day 4), and exposes 5 routes:
  - `GET /api/health`
  - `POST /api/knowledge/sync`
  - `GET /api/knowledge/files`
  - `GET /api/knowledge/search`
  - `POST /api/llm/ping`
- **`backend/sample_data/`**: Synthetic Teams `.vtt` (`phoenix_2026-12-08_sprint_sync.vtt`) and Markdown notes (`atlas_2026-12-10_client_checkin.md`) containing deliberate open action items for testing.

---

## 3. Key Concepts Learned

1. **`.gitignore` vs. `.env.example` vs. `.env`**
   - `.env` stores real local secrets, API keys, and private folder paths — it must **never** be committed.
   - `.env.example` is a blank template pushed to GitHub so anyone cloning the repo knows which variables to configure.
   - `.gitignore` tells Git to ignore `.env`, `.venv/`, `backend/data/`, and SQLite/Chroma files so real work transcripts and keys are never leaked.

2. **Why SQLite WAL Mode Works Well with FastAPI**
   - Enabling `PRAGMA journal_mode=WAL;` (Write-Ahead Logging) with `check_same_thread=False` lets concurrent FastAPI requests read while writes occur, preventing `"database is locked"` errors without needing Postgres or Docker.

3. **Unified OpenAI-Compatible Client Pattern**
   - Ollama, Google Gemini, and OpenRouter all support the OpenAI `/v1/chat/completions` interface. Switching `LLM_PROVIDER` and `base_url` in one helper (`llm_client.py`) lets every agent stay provider-agnostic.

4. **RAG Ingestion Design**
   - **SHA-256 deduplication:** Checks file hashes in SQLite before parsing/embedding so repeated syncs skip unchanged files.
   - **Overlapping chunks (800 chars, 120 overlap):** Prevents action items or key sentences from getting cut off at chunk boundaries.
   - **Lazy-loaded embeddings:** Deferring `SentenceTransformer(...)` until first use keeps FastAPI startup instantaneous.
   - **Grounded metadata:** Saving `filename`, `project`, and `speakers` in ChromaDB lets downstream agents cite exact source transcripts instead of hallucinating.

---

## 4. Debugging Lessons from Day 1

- **Package Path Placement Matters:** Putting `llm_client.py` and `transcript_parser.py` in `app/` instead of `app/services/` triggered `ModuleNotFoundError: No module named 'app.services.llm_client'`. Keep service modules inside `app/services/` to match `from app.services...` imports.
- **`.env.example` Does Not Update `.env`:** Editing `.env.example` leaves the active `.env` unchanged. Always sync changes into `.env` (and hard-restart `uvicorn`, because `uvicorn --reload` watches `.py` files in `backend/`, not `../.env`).
- **CPU Inference & Model Sizing (Local Ollama):**
  - Hardware context: Intel Core i5-1135G7, 16 GB RAM, integrated Intel Iris Xe (no dedicated NVIDIA GPU), so Ollama runs 100% on CPU.
  - `qwen3.5:latest` (6.2 GB + default thinking tokens) took >1–3 minutes even for a 1-sentence ping.
  - Switching `.env` to `OLLAMA_MODEL=phi4-mini:latest` (2.5 GB, no thinking-token overhead), stopping the old loaded model (`ollama stop qwen3.5:latest`), and restarting `uvicorn` brought `/api/llm/ping` down to **under 10 seconds**.
- **Handy Diagnostic Commands:**
  ```powershell
  # See which model Ollama currently has loaded in memory and CPU/GPU split
  ollama ps

  # Unload a heavy model from RAM
  ollama stop qwen3.5:latest

  # Verify what settings FastAPI actually loads from .env
  cd D:\Learning\AI\AI_core\projects\ai-meeting-brief-agent\backend
  uv run python -c "from app.config import settings; print(settings.llm_provider, settings.ollama_model)"
  ```

---

## 5. Verification Checklist & Next Up (Day 2)

### Start Server & Verify in Swagger (`http://127.0.0.1:8000/docs`)
```powershell
cd D:\Learning\AI\AI_core\projects\ai-meeting-brief-agent\backend
uv run uvicorn app.main:app --reload
```

- [x] `GET /api/health` → `status: "ok"`, `llm_provider: "ollama"`
- [x] `POST /api/knowledge/sync` → indexes both sample files on first run; skips both on second run
- [x] `GET /api/knowledge/search` → returns matching chunks + metadata (e.g. `q=rollback runbook`)
- [x] `POST /api/llm/ping` → responds locally via `phi4-mini:latest` in `< 10s`

### Next Up — Day 2
1. **`CalendarScannerAgent`**: Parse Outlook/Google `.ics` feeds & JSON invites and detect Teams / Google Meet links.
2. **`ContextRAGAgent`**: Query ChromaDB for upcoming meeting attendees/topics and extract **pending vs. resolved action items** with transcript citations.
3. Expose `/api/meetings/*` endpoints to test calendar scanning and pending-item extraction in `/docs`.
