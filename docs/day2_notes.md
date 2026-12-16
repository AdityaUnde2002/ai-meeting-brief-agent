# Day 2 Notes — AI Meeting Brief Agent

**Date:** 2026-12-16  
**Focus:** Calendar Scanning (Teams & Google Meet `.ics`) + LangChain RAG (`ContextRAGAgent`) + SQLite Action Items + Modular FastAPI Routes

---

## 1. Day 2 Goal & Stack Additions

Today we built the first two real agents—**`CalendarScannerAgent`** and **`ContextRAGAgent`**—and wired them into FastAPI using modular `APIRouter` routes.

### New Dependencies Added (`uv add`)
- `icalendar` — parses standard `.ics` calendar files/feeds exported from Outlook/Teams and Google Calendar.
- `httpx` — fetches remote `https://...ics` calendar links (and prepares us for webhook alerts on Day 3).
- `langchain-core`, `langchain-ollama`, `langchain-openai` — provides `ChatPromptTemplate`, LCEL (`prompt | llm`), and `.with_structured_output(PydanticModel)`.
- `langgraph` — installed today so we can build a stateful `StateGraph` orchestrator on Day 3.

### Architectural Decision: LangChain + LangGraph on Top of Day 1
- **Day 1 stays intact:** FastAPI + SQLModel (SQLite WAL) + ChromaDB + `all-MiniLM-L6-v2` embeddings remain clean and untouched.
- **Day 2 (LangChain):** Individual LLM reasoning steps use `ChatPromptTemplate | get_chat_model().with_structured_output(...)` for schema-enforced structured extraction.
- **Day 3 (LangGraph):** A LangGraph `StateGraph` will connect all agents with typed state, conditional branching, and real-time node streaming into SSE.

---

## 2. What We Built Today (File Map)

```text
ai-meeting-brief-agent/
├── .env / .env.example                     # Added CALENDAR_SOURCE & INTERNAL_EMAIL_DOMAIN
├── docs/
│   ├── day1_notes.md
│   └── day2_notes.md                       # These notes
└── backend/
    ├── pyproject.toml                      # Added icalendar, httpx, langchain-*, langgraph
    ├── sample_data/
    │   ├── phoenix_2026-12-08_sprint_sync.vtt
    │   ├── phoenix_2026-12-15_mid_sprint_check.vtt  # NEW: Week 2 follow-up transcript
    │   ├── atlas_2026-12-10_client_checkin.md
    │   └── sample_calendar.ics                      # NEW: 2 Teams + 1 Google Meet invites
    └── app/
        ├── config.py                       # Added calendar_source, internal_email_domain, resolved_calendar_source
        ├── models.py                       # Added Meeting and ActionItem SQLModel tables
        ├── main.py                         # Included meetings_router + added llm_model to /api/health
        ├── api/
        │   └── routes_meetings.py          # NEW: APIRouter for meetings & action items
        ├── services/
        │   ├── calendar_source.py          # NEW: .ics (local/URL) & .json calendar parser
        │   └── llm_client.py               # Added get_chat_model() for LangChain
        └── agents/
            ├── base.py                     # NEW: BaseAgent with listener hooks for SSE
            ├── calendar_scanner.py         # NEW: CalendarScannerAgent
            └── context_rag.py              # NEW: LangChain ContextRAGAgent
```

### Component Breakdown
- **`backend/sample_data/phoenix_2026-12-15_mid_sprint_check.vtt`**: Multi-week follow-up where Rahul completes his Day 1 task (staging API keys), Aditya's rollback runbook stays pending, and Sneha gets a new Grafana retry alert task.
- **`backend/sample_data/sample_calendar.ics`**: Contains 3 upcoming events—*Phoenix Weekly Sprint Sync* (Teams, internal), *Atlas Analytics Q1 Review & SSO Kickoff* (Google Meet, external), and *Quick Team Morning Standup* (Teams, internal).
- **`backend/app/config.py`**: Added `calendar_source`, `internal_email_domain`, `resolved_calendar_source` (keeps `http(s)://` URLs as-is, resolves local paths relative to `backend/`), and aligned fallback `ollama_model` to `"phi4-mini:latest"`.
- **`backend/app/models.py`**: Added:
  - `Meeting` (`external_id`, `title`, `start_time`, `end_time`, `platform`, `join_url`, `attendees`, `description`, `project_hint`, `is_external`, `last_analyzed_at`).
  - `ActionItem` (`meeting_id` FK → `meeting.id`, `project`, `owner`, `task`, `due_date`, `status`, `source_file`, `created_at`).
- **`backend/app/agents/base.py`**: `BaseAgent` logs events with `name` and `color` and maintains `_listeners` hooks so Day 3's SSE stream can broadcast agent logs live to React without refactoring agents.
- **`backend/app/services/calendar_source.py`**: Parses `.ics` files/URLs and `.json` files via `load_calendar_events()`, auto-detects `teams.microsoft.com` vs. `meet.google.com` join links, and flags `is_external` by comparing attendee email domains against `INTERNAL_EMAIL_DOMAIN`.
- **`backend/app/services/llm_client.py`**: Added `get_chat_model()` returning `ChatOllama` (stripping `/v1` from `OLLAMA_BASE_URL`) or `ChatOpenAI` (for Gemini/OpenRouter).
- **`backend/app/agents/calendar_scanner.py`**: `CalendarScannerAgent.scan()` filters events by `lookahead_hours` (or `include_all=True`), infers `project_hint` (skipping generic words like `weekly`, `sync`, `standup`), and upserts `Meeting` rows in SQLite.
- **`backend/app/agents/context_rag.py`**: `ContextRAGAgent.analyze()` searches ChromaDB, keeps chunks with `distance < 1.35`, sorts chronologically by filename, runs `PROMPT | get_chat_model().with_structured_output(LLMContextExtraction)`, and deduplicates/saves open `ActionItem` rows to SQLite.
- **`backend/app/api/routes_meetings.py` & `backend/app/main.py`**: Exposes 4 new routes via `APIRouter(prefix="/api")`:
  - `GET /api/meetings/upcoming`
  - `POST /api/meetings/{meeting_id}/analyze`
  - `GET /api/action-items`
  - `PATCH /api/action-items/{item_id}`
  - Plus `"llm_model"` added to `GET /api/health`.

---

## 3. Key Concepts Learned

1. **Parsing Real `.ics` Calendars Across Platforms**
   - Both Microsoft Outlook/Teams and Google Calendar export standard `VEVENT` blocks.
   - Real `.ics` quirks handled in `calendar_source.py`: `ATTENDEE` can be `None`, a single `vCalAddress`, or a `list`; `DTSTART`/`DTEND` can be timezone-aware `datetime`, naive `datetime`, or `date` (all normalized to UTC).

2. **Modular FastAPI with `APIRouter`**
   - Splitting endpoints into `app/api/routes_meetings.py` and mounting via `app.include_router(meetings_router)` keeps `main.py` clean as the API grows.
   - Note: FastAPI wraps included routers as `_IncludedRouter` inside `app.routes`; use `app.openapi()["paths"]` (or `/docs`) to inspect all registered paths.

3. **LangChain LCEL & `.with_structured_output(PydanticModel)`**
   - Composing `PROMPT | llm` creates a clean, runnable pipeline.
   - On `ChatOllama`, `.with_structured_output(...)` leverages Ollama's native JSON-schema constrained decoding so responses match `LLMContextExtraction` without fragile regex parsing.

4. **`ChatOllama` vs. OpenAI SDK Base URL**
   - OpenAI-compatible SDK clients expect `http://localhost:11434/v1`.
   - LangChain's `ChatOllama` expects the root Ollama host `http://localhost:11434` (without `/v1`), so `get_chat_model()` strips `/v1` cleanly from the single `.env` setting.

5. **Chronological RAG Sorting**
   - Vector search returns chunks ordered by similarity distance, not time. Sorting hits by `(filename, chunk_index)` ensures `2026-12-08` is presented *before* `2026-12-15` so the model can tell what was resolved later.

---

## 4. Debugging & Evaluation Lessons from Day 2

- **Exact Filenames Matter:** Typos like `calander_source.py` / `calender_source.py` or `sample_calander.ics` immediately cause `ModuleNotFoundError` or `FileNotFoundError`.
- **Class Indentation in `models.py`:** Having `class Meeting` indented inside `IngestedFile` broke module loading with an `IndentationError`—SQLModel tables must be top-level classes.
- **Small-Model Structured Output Evaluation (`phi4-mini:latest`):**
  - **What worked:** `with_structured_output(LLMContextExtraction)` returned valid JSON reliably with zero parsing errors, and all 3 meetings + 9 API routes wired cleanly.
  - **What needs tuning (great real-world LLM lesson!):**
    1. *Retrieval spillover:* With only 3 chunks in ChromaDB and shared attendees (like Priya Nair appearing in both projects), `distance < 1.35` let `atlas_2026-12-10_client_checkin.md` slip into the Phoenix query. Filtering ChromaDB by `where={"project": meeting.project_hint}` (when a matching project exists) will prevent cross-project bleed.
    2. *Status & owner accuracy on 3.8B models:* `phi4-mini:latest` placed all 4 extracted tasks into `resolved_items` (including still-open *"Draft rollback runbook"* and *"Verify Grafana retry alert"*), left `owner` as `"Unassigned"`, and copied the header into `recap`.
    3. **Tuning plan before Day 3:** Filter RAG hits by project metadata + tighten the prompt with a concrete 1-shot example + use a flatter single list `items: list[{owner, task, status: "pending" | "resolved", source_file}]` (smaller models classify a field on each item much more accurately than routing across two separate lists!).

---

## 5. Verification Commands, Git Commit & Next Up

### Run Server & Test in Swagger (`http://127.0.0.1:8000/docs`)
```powershell
cd D:\Learning\AI\AI_core\projects\ai-meeting-brief-agent\backend
uv run uvicorn app.main:app --reload
```

Endpoints to verify:
- [x] `POST /api/knowledge/sync` → indexes `phoenix_2026-12-15_mid_sprint_check.vtt`, skips the 2 Day 1 files
- [x] `GET /api/meetings/upcoming?include_all=true` → returns all 3 meetings (`teams` and `google_meet`, `is_external` flagged)
- [x] `POST /api/meetings/1/analyze` → runs LangChain structured extraction (`pending_items` tuning scheduled next!)
- [x] `GET /api/action-items` & `PATCH /api/action-items/{id}` → updates `status` in SQLite

### Commit Day 2 Progress
```powershell
cd D:\Learning\AI\AI_core\projects\ai-meeting-brief-agent
git status   # verify .env and backend/data/ are NOT listed
git add .
git commit -m "Day 2: ICS calendar scanner, LangChain ContextRAGAgent, Meeting & ActionItem models"
git push
```

### Next Up — Day 3
1. Tune `ContextRAGAgent` (project metadata filter + flat `items` schema + 1-shot example) so `phi4-mini:latest` nails pending vs. resolved items and owner names.
2. Build **`PriorityScorerAgent`**, **`ExternalIntelAgent`** (optional RSS news), **`BriefSynthesizerAgent`** (1-page brief + suggested agenda), and **`MessagingAgent`** (Teams Adaptive Card / Google Chat / Pushover).
3. Wire everything together with a **LangGraph `StateGraph`** (conditional routing + streaming node updates via FastAPI **SSE**).
