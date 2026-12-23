# Day 4 Notes — AI Meeting Brief Agent

**Date:** 2026-12-18  
**Focus:** LangGraph `StateGraph` Orchestration + Real-Time SSE Streaming + React/TypeScript/Tailwind Core Dashboard

---

## 1. Day 4 Goal

Complete the multi-agent backend with **LangGraph** (`StateGraph` + conditional branching), **1-page brief synthesis**, **Teams/Google Chat alerts**, and **Server-Sent Events (SSE)**—then build the **React + Vite + TypeScript + Tailwind CSS v4** Command Center UI.

---

## 2. Part 1 — LangGraph Backend (File Map & Breakdown)

```text
backend/app/
├── main.py                              # Mounted runs_router + imported log_bus at startup
├── api/
│   └── routes_runs.py                   # NEW: /api/runs/*, /api/briefs/*, /api/logs/stream, /api/graph/mermaid
├── services/
│   └── log_stream.py                    # NEW: Thread-safe + asyncio-safe AgentLogBus for SSE
└── agents/
    ├── brief_synthesizer.py             # NEW: 1-page brief & agenda generator + SQLite upsert
    ├── messaging_agent.py               # NEW: Teams Adaptive Card / Google Chat / Pushover / console
    └── prep_graph.py                    # NEW: Compiled LangGraph StateGraph orchestrator
```

### LangGraph Workflow (`prep_graph.py`)
```mermaid
flowchart TD
    START([__start__]) --> context_rag
    context_rag --> priority_scorer
    priority_scorer -->|is_external == True| external_intel
    priority_scorer -->|is_external == False| brief_synthesizer
    external_intel --> brief_synthesizer
    brief_synthesizer -->|score >= threshold| notify_user
    brief_synthesizer -->|score < threshold| END([__end__])
    notify_user --> END
```

### Component Breakdown
- **`backend/app/services/log_stream.py`**:
  - `AgentLogBus` maintains a 100-event `deque` ring buffer and a list of `(asyncio_loop, asyncio.Queue)` subscribers protected by a `threading.Lock`.
  - Registered `BaseAgent.register_listener(log_bus.publish)` so every agent `.log(...)` call inside FastAPI's sync worker threads safely dispatches to the async SSE loop via `loop.call_soon_threadsafe(...)`.
- **`backend/app/agents/brief_synthesizer.py`**:
  - `BriefSynthesizerAgent` (`color = "emerald"`) runs a LangChain LCEL chain (`BRIEF_PROMPT | get_chat_model().with_structured_output(LLMBriefDraft)`) to generate 3–5 time-boxed agenda items and 3 sharp talking points, with a deterministic fallback if the local LLM errors or returns empty lists.
  - Upserts the formatted 1-page brief into SQLite's `MeetingBrief` table.
- **`backend/app/agents/messaging_agent.py`**:
  - `MessagingAgent` (`color = "rose"`) dispatches alerts in priority order: **Teams Workflows Adaptive Card** → **Google Chat** → **Pushover** → **Console log fallback**, persisting `notified` and `notification_channel` back to `MeetingBrief`.
- **`backend/app/agents/prep_graph.py`**:
  - Defines `PrepState(TypedDict, total=False)` and compiles `prep_graph = builder.compile()` with `add_conditional_edges` for `_route_after_priority` and `_route_after_brief`.
  - Exposes `run_prep_graph(meeting, session)` and `get_graph_mermaid()`.
- **`backend/app/api/routes_runs.py`**:
  - `GET /api/logs/stream` — async SSE `StreamingResponse` replaying recent history + live agent events + 15s keepalives.
  - `GET /api/logs/recent` — recent log snapshot.
  - `POST /api/runs/prep/{meeting_id}` — runs `run_prep_graph` for one meeting (maps `httpx.ConnectError` to a clear HTTP `503` if Ollama is offline).
  - `POST /api/runs/prep-all` — syncs transcripts → scans calendar → runs `run_prep_graph` across all upcoming meetings.
  - `GET /api/briefs` & `GET /api/briefs/{meeting_id}` — returns saved briefs joined with `Meeting` and `ActionItem` rows.
  - `GET /api/graph/mermaid` — returns the live LangGraph Mermaid diagram.

---

## 3. Part 2 — React Core Dashboard (`frontend/`)

```text
frontend/
├── index.html
├── package.json                         # React 19, Vite 6, TypeScript 5.8, Tailwind v4, lucide-react
├── vite.config.ts                       # Proxies /api -> http://127.0.0.1:8000
├── tsconfig.json / tsconfig.app.json / tsconfig.node.json
└── src/
    ├── index.css                        # Tailwind v4 import + :focus-visible + visually-hidden utility
    ├── main.tsx
    ├── App.tsx                          # Header, Primary nav (Dashboard / Knowledge Base / Settings), API health pill
    ├── api/client.ts                    # Typed interfaces & fetch wrappers
    ├── hooks/useAgentStream.ts          # EventSource hook for /api/logs/stream
    ├── pages/Dashboard.tsx              # Command Center state, Run Prep All, optimistic action-item toggle
    └── components/
        ├── MeetingList.tsx              # Teams / Google Meet badges, priority pills, Join & Prep actions
        ├── BriefViewer.tsx              # Context snapshot, checkable action items, Copy Agenda, citations
        └── AgentLogFeed.tsx             # Color-coded live SSE log stream with auto-scroll
```

---

## 4. Key Concepts Learned

1. **LangGraph `StateGraph` & Conditional Routing**
   - Modeling agent collaboration as typed `PrepState` + pure node functions + `add_conditional_edges(...)` gives deterministic branching (`external_intel` only on external calls; `notify_user` only when `score >= threshold`) that works reliably even with small local models.
2. **Thread-Safe Sync → Async SSE Bridge**
   - Standard FastAPI `def` endpoints run in AnyIO worker threads while `StreamingResponse` runs on the main asyncio event loop. Calling `loop.call_soon_threadsafe(queue.put_nowait, event)` bridges the two cleanly without race conditions.
3. **Vite `/api` Proxy + Tailwind CSS v4**
   - Proxying `/api` in `vite.config.ts` avoids CORS friction during dev and lets React call relative `/api/...` URLs seamlessly.
4. **TypeScript Narrowing & Accessible React UI**
   - Explicitly typing `const nextStatus: ActionItem["status"] = ...` avoids literal widening to `string` under strict TS.
   - Semantic landmarks (`<header>`, `<nav>`, `<main>`), skip link, native `<button>`/`<label htmlFor>` pairs outside `<ul>`, `Intl.DateTimeFormat`, and a single `aria-live="polite"` announcer keep the dashboard keyboard- and screen-reader-friendly.

---

## 5. Verification & How to Run Full-Stack Locally

### Verified on Day 4
- **Backend:** All **16** `/api/*` endpoints registered in OpenAPI (`app.openapi()["paths"]`) and `get_graph_mermaid()` rendered the compiled `StateGraph`. *(Ollama was offline during verification—`OLLAMA_UP: False`—so live LLM runs happen once Ollama is started.)*
- **Frontend:** `npm run build` (`tsc -b && vite build`) exited `0` (`dist/assets/index-BrKEw4sd.js`, `253.82 kB`).
- **Git Hygiene:** `git check-ignore -v frontend/node_modules frontend/dist` confirmed both are excluded by `.gitignore`.

### Run Locally in 3 Terminals
1. **Start Ollama** (open the Ollama app or run `ollama serve`).
2. **Backend (`backend/`):**
   ```powershell
   cd D:\Learning\AI\AI_core\projects\ai-meeting-brief-agent\backend
   uv run uvicorn app.main:app --reload
   ```
3. **Frontend (`frontend/`):**
   ```powershell
   cd D:\Learning\AI\AI_core\projects\ai-meeting-brief-agent\frontend
   npm run dev
   ```
4. Open **`http://localhost:5173`** and click **Run Prep All**.

### Next Up — Day 5
- `routes_knowledge.py` (drag-and-drop upload, quick post-meeting notes dump, 2D ChromaDB cluster map)
- `routes_settings.py` (runtime provider/threshold/folder settings + Test Alert button)
- React **Knowledge Base** and **Settings** pages
- `eval_rag.py` pending-item accuracy script + complete `README.md`
