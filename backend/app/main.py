from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session, select

from app.api.routes_meetings import router as meetings_router
from app.api.routes_runs import router as runs_router
from app.config import settings
from app.database import get_session, init_db
from app.models import IngestedFile
from app.services.llm_client import quick_chat
from app.services.log_stream import log_bus  # noqa: F401 - registers SSE listener
from app.services.vector_store import vector_store


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="AI Meeting Brief Agent API",
    version="0.1.0",
    lifespan=lifespan,
)

# Allow React dev server (Day 4) to talk to FastAPI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:5174"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(meetings_router)
app.include_router(runs_router)


@app.get("/api/health")
def health():
    model_map = {
        "ollama": settings.ollama_model,
        "gemini": settings.gemini_model,
        "openrouter": settings.openrouter_model,
    }
    return {
        "status": "ok",
        "llm_provider": settings.llm_provider,
        "llm_model": model_map.get(settings.llm_provider, ""),
        "transcripts_dir": str(settings.resolved_transcripts_dir),
        "vector_chunks": vector_store.collection.count(),
    }


@app.post("/api/knowledge/sync")
def sync_transcripts(session: Session = Depends(get_session)):
    return vector_store.sync_folder(session)


@app.get("/api/knowledge/files")
def list_ingested_files(session: Session = Depends(get_session)):
    return session.exec(select(IngestedFile)).all()


@app.get("/api/knowledge/search")
def search_knowledge(
    q: str = Query(..., description="Search past meetings by topic, project, or speaker"),
    k: int = 4,
):
    return {"query": q, "results": vector_store.search(q, n_results=k)}


@app.post("/api/llm/ping")
def ping_llm(prompt: str = "Say hello in one short sentence."):
    return {"provider": settings.llm_provider, "reply": quick_chat(prompt)}