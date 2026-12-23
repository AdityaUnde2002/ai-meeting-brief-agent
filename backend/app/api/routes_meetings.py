from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlmodel import Session, select

from app.agents.calendar_scanner import CalendarScannerAgent
from app.agents.context_rag import ContextRAGAgent
from app.database import get_session
from app.models import ActionItem, Meeting

router = APIRouter(prefix="/api", tags=["Meetings & Action Items"])

calendar_scanner = CalendarScannerAgent()
context_rag = ContextRAGAgent()


class ActionItemUpdate(BaseModel):
    status: Literal["open", "completed"]


@router.get("/meetings/upcoming")
def get_upcoming_meetings(
    lookahead_hours: int = Query(72, ge=1, le=720),
    include_all: bool = Query(False, description="Include all events in calendar regardless of date"),
    session: Session = Depends(get_session),
):
    meetings = calendar_scanner.scan(
        session=session,
        lookahead_hours=lookahead_hours,
        include_all=include_all,
    )
    return {"count": len(meetings), "meetings": [m.model_dump(mode="json") for m in meetings]}


@router.post("/meetings/{meeting_id}/analyze")
def analyze_meeting(meeting_id: int, session: Session = Depends(get_session)):
    meeting = session.get(Meeting, meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return context_rag.analyze(meeting=meeting, session=session)


@router.get("/action-items")
def list_action_items(
    status: Literal["open", "completed"] | None = None,
    project: str | None = None,
    session: Session = Depends(get_session),
):
    stmt = select(ActionItem)
    if status:
        stmt = stmt.where(ActionItem.status == status)
    if project:
        stmt = stmt.where(ActionItem.project == project)
    items = session.exec(stmt).all()
    return {"count": len(items), "items": [i.model_dump(mode="json") for i in items]}


@router.patch("/action-items/{item_id}")
def update_action_item(
    item_id: int,
    payload: ActionItemUpdate,
    session: Session = Depends(get_session),
):
    item = session.get(ActionItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Action item not found")
    item.status = payload.status
    session.add(item)
    session.commit()
    session.refresh(item)
    return item
