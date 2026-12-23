from datetime import datetime, timedelta, timezone
import re
from sqlmodel import Session, select

from app.agents.base import BaseAgent
from app.models import Meeting
from app.services.calendar_source import load_calendar_events

STOP_WORDS = {
    "weekly",
    "daily",
    "monthly",
    "quick",
    "team",
    "sync",
    "review",
    "meeting",
    "call",
    "standup",
}


def _infer_project_hint(title: str) -> str:
    for token in re.split(r"[\s:\-\/&,]+", title):
        clean = token.strip()
        if len(clean) >= 3 and clean.lower() not in STOP_WORDS:
            return clean.capitalize()
    return "General"


class CalendarScannerAgent(BaseAgent):
    name = "Calendar Scanner Agent"
    color = "cyan"

    def scan(
        self,
        session: Session,
        lookahead_hours: int = 72,
        include_all: bool = False,
    ) -> list[Meeting]:
        """Scan calendar source, upsert upcoming meetings into SQLite, and return them."""
        self.log("Scanning calendar for upcoming Teams / Google Meet invites")
        raw_events = load_calendar_events()

        now = datetime.now(timezone.utc)
        cutoff = now + timedelta(hours=lookahead_hours)

        saved: list[Meeting] = []
        for ev in raw_events:
            if not include_all and not (now - timedelta(hours=1) <= ev.start_time <= cutoff):
                continue

            existing = session.exec(
                select(Meeting).where(Meeting.external_id == ev.external_id)
            ).first()

            attendees_str = ", ".join(ev.attendees)
            project_hint = _infer_project_hint(ev.title)

            if existing:
                existing.title = ev.title
                existing.start_time = ev.start_time
                existing.end_time = ev.end_time
                existing.platform = ev.platform
                existing.join_url = ev.join_url
                existing.attendees = attendees_str
                existing.description = ev.description
                existing.project_hint = project_hint
                existing.is_external = ev.is_external
                meeting = existing
            else:
                meeting = Meeting(
                    external_id=ev.external_id,
                    title=ev.title,
                    start_time=ev.start_time,
                    end_time=ev.end_time,
                    platform=ev.platform,
                    join_url=ev.join_url,
                    attendees=attendees_str,
                    description=ev.description,
                    project_hint=project_hint,
                    is_external=ev.is_external,
                )
                session.add(meeting)

            saved.append(meeting)

        session.commit()
        for meeting in saved:
            session.refresh(meeting)

        self.log(f"Found {len(saved)} upcoming meeting(s)")
        return saved
