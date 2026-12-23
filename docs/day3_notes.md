# Day 3 Notes — AI Meeting Brief Agent

**Date:** 2026-12-17  
**Focus:** RAG Accuracy Tuning for Small Local Models + `MeetingBrief` Schema + `PriorityScorerAgent` + `ExternalIntelAgent`

---

## 1. Day 3 Goal & Stack Additions

On Day 3 (Part A), we resolved the RAG classification gaps spotted on Day 2 and added the scoring, external intelligence, and database foundations needed before wiring the full LangGraph orchestrator.

### New Dependencies & Config Added
- **`feedparser` (`uv add feedparser`):** Free RSS reader used by `ExternalIntelAgent` to query Google News RSS without needing a paid search API.
- **`.env` / `.env.example` / `backend/app/config.py`:**
  - `ALERT_PRIORITY_THRESHOLD=60` — minimum priority score required before sending an alert.
  - `TEAMS_WEBHOOK_URL` — Microsoft Teams Workflows incoming webhook (Adaptive Card).
  - `GCHAT_WEBHOOK_URL` — Google Chat incoming webhook.
  - `PUSHOVER_USER` & `PUSHOVER_TOKEN` — optional Pushover mobile alert fallback.

---

## 2. What We Built Today (File Map)

```text
ai-meeting-brief-agent/
├── .env / .env.example                     # Added ALERT_PRIORITY_THRESHOLD & webhook keys
├── docs/
│   └── day3_notes.md                       # These notes
└── backend/
    ├── pyproject.toml / uv.lock            # Added feedparser
    └── app/
        ├── config.py                       # Matching Settings fields for threshold & webhooks
        ├── models.py                       # Added MeetingBrief SQLModel table
        ├── services/
        │   └── vector_store.py             # Added ChromaDB project metadata filtering
        └── agents/
            ├── context_rag.py              # Tuned flat schema + 1-shot example + tighter cutoff
            ├── priority_scorer.py          # NEW: Deterministic 0-100 stakes scorer
            └── external_intel.py           # NEW: Google News RSS lookup for external calls
```

### Component Breakdown
- **`backend/app/services/vector_store.py`**:
  - Updated `search(query, n_results=5, project=None)` to check `self.collection.get(where={"project": project})["ids"]` when `project` is set (and not `"General"`).
  - When matching chunks exist, scopes ChromaDB's query with `where={"project": project}` and caps `n_results` to `len(matched_ids)`—eliminating cross-project bleed (for example, stopping Atlas notes from leaking into Phoenix queries).
- **`backend/app/agents/context_rag.py`**:
  - Replaced the two-list schema (`pending_items` vs. `resolved_items`) with a single flat `items: list[ExtractedItem]` schema where each item carries `status: Literal["pending", "resolved"]`.
  - Lowered `temperature` to `0.0`, tightened distance filter to `< 1.25`, and added a concrete 1-shot chronological example (Maya/Sam/Nina) so `phi4-mini:latest` reliably preserves owner names and classifies open vs. closed tasks.
- **`backend/app/models.py`**:
  - Added `MeetingBrief` (`meeting_id` unique FK → `meeting.id`, `priority_score`, `priority_level`, `priority_reasons`, `recap`, `agenda_markdown`, `talking_points_markdown`, `external_intel_markdown`, `full_brief_markdown`, `citations`, `notified`, `notification_channel`, `updated_at`).
- **`backend/app/agents/priority_scorer.py`**:
  - Implemented `PriorityScorerAgent` (`color = "amber"`): fast, deterministic `0–100` stakes scorer combining base `20` + external attendee (`+25`) + open action items (`+15` each, capped at `+35`) + matched transcripts (`+10`) + `>=3` attendees (`+10`) + high-stakes keywords (`+5`).
- **`backend/app/agents/external_intel.py`**:
  - Implemented `ExternalIntelAgent` (`color = "purple"`): pulls up to 3 public Google News RSS items via `feedparser` for external meetings, failing gracefully if offline or blocked.

---

## 3. Key Concepts & Lessons Learned

1. **Flat Schemas Beat Multi-Bucket Routing on Small Models (3.8B)**
   - Asking `phi4-mini:latest` to route tasks into two separate top-level lists caused all tasks to land in `resolved_items`. Using one flat list (`items`) with an explicit `status: "pending" | "resolved"` field + a 1-shot chronological example makes classification far more reliable.
2. **Metadata Filtering Before Vector Similarity**
   - When multiple projects share the same team members (like Priya Nair), semantic similarity alone can pull in the wrong project. Filtering ChromaDB by `where={"project": ...}` whenever project chunks exist guarantees clean isolation.
3. **Deterministic Scoring Where Speed & Explainability Matter**
   - Not every agent needs an LLM call. `PriorityScorerAgent` computes a transparent breakdown (`+25 external`, `+15 open item`) in milliseconds without adding CPU inference latency.
4. **Always Check Local Ollama After a Reboot**
   - Hitting `httpx.ConnectError: [WinError 10061]` against `localhost:11434` simply means Ollama isn't running yet (launch the Ollama app or run `ollama serve`).

---

## 4. Verification & Git Commit

- **Verified:**
  - `vector_store.py` project filter retrieved **only** `['phoenix_2026-12-08_sprint_sync.vtt', 'phoenix_2026-12-15_mid_sprint_check.vtt']`.
  - `PriorityScorerAgent` scored Phoenix at `60/100 (HIGH)` with 1 mock open item.
  - `ExternalIntelAgent` fetched `2` live RSS news headlines for Atlas.
- **GitHub Commit:** `5a45f76` (`Day 3 Part A: tuned ContextRAGAgent, MeetingBrief model, PriorityScorerAgent, ExternalIntelAgent`) pushed to `origin/main`.
