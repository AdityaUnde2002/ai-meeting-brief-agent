import asyncio
import json
import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select

from app.agents.calendar_scanner import CalendarScannerAgent
from app.agents.prep_graph import get_graph_mermaid, run_prep_graph
from app.database import get_session
from app.models import ActionItem, Meeting, MeetingBrief
from app.services.log_stream import log_bus
from app.services.vector_store import vector_store

router = APIRouter(prefix="/api", tags=["LangGraph Runs, Briefs & Logs"])

calendar_scanner = CalendarScannerAgent()


def _serialize_brief(
    brief: MeetingBrief,
    meeting: Meeting | None,
    action_items: list[ActionItem],
) -> dict:
    return {
        "brief": brief.model_dump(mode="json"),
        "meeting": meeting.model_dump(mode="json") if meeting else None,
        "action_items": [item.model_dump(mode="json") for item in action_items],
        "open_action_count": sum(1 for item in action_items if item.status == "open"),
    }


@router.get("/logs/stream")
async def stream_agent_logs(request: Request):
    sub = log_bus.subscribe()
    _, queue = sub

    async def event_generator():
        try:
            for item in log_bus.recent():
                yield f"data: {json.dumps(item)}\n\n"

            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(event)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            log_bus.unsubscribe(sub)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/logs/recent")
def get_recent_logs():
    return {"events": log_bus.recent()}


@router.post("/runs/prep/{meeting_id}")
def run_prep_for_meeting(meeting_id: int, session: Session = Depends(get_session)):
    meeting = session.get(Meeting, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    try:
        brief = run_prep_graph(meeting=meeting, session=session)
    except httpx.ConnectError as exc:
        raise HTTPException(
            status_code=503,
            detail="Cannot connect to local Ollama (localhost:11434). Start Ollama or switch LLM_PROVIDER in .env.",
        ) from exc

    items = session.exec(select(ActionItem).where(ActionItem.meeting_id == meeting.id)).all()
    return _serialize_brief(brief, meeting, items)


@router.post("/runs/prep-all")
def run_prep_all(
    include_all: bool = Query(True),
    lookahead_hours: int = Query(72, ge=1, le=720),
    session: Session = Depends(get_session),
):
    sync_summary = vector_store.sync_folder(session)
    meetings = calendar_scanner.scan(
        session=session,
        lookahead_hours=lookahead_hours,
        include_all=include_all,
    )

    results = []
    try:
        for meeting in meetings:
            brief = run_prep_graph(meeting=meeting, session=session)
            items = session.exec(
                select(ActionItem).where(ActionItem.meeting_id == meeting.id)
            ).all()
            results.append(_serialize_brief(brief, meeting, items))
    except httpx.ConnectError as exc:
        raise HTTPException(
            status_code=503,
            detail="Cannot connect to local Ollama (localhost:11434). Start Ollama or switch LLM_PROVIDER in .env.",
        ) from exc

    return {
        "sync": sync_summary,
        "processed": len(results),
        "briefs": results,
    }


@router.get("/briefs")
def list_briefs(session: Session = Depends(get_session)):
    briefs = session.exec(select(MeetingBrief)).all()
    bundles = []
    for brief in briefs:
        meeting = session.get(Meeting, brief.meeting_id)
        items = session.exec(
            select(ActionItem).where(ActionItem.meeting_id == brief.meeting_id)
        ).all()
        bundles.append(_serialize_brief(brief, meeting, items))

    bundles.sort(
        key=lambda b: b["meeting"]["start_time"] if b["meeting"] else "",
    )
    return {"count": len(bundles), "briefs": bundles}


@router.get("/briefs/{meeting_id}")
def get_brief_for_meeting(meeting_id: int, session: Session = Depends(get_session)):
    brief = session.exec(
        select(MeetingBrief).where(MeetingBrief.meeting_id == meeting_id)
    ).first()
    if not brief:
        raise HTTPException(status_code=404, detail="Brief not found for this meeting")
    meeting = session.get(Meeting, meeting_id)
    items = session.exec(select(ActionItem).where(ActionItem.meeting_id == meeting_id)).all()
    return _serialize_brief(brief, meeting, items)


@router.get("/graph/mermaid")
def graph_mermaid():
    return {"mermaid": get_graph_mermaid()}
