from dataclasses import dataclass
from datetime import date, datetime, timezone
import json
from pathlib import Path
import re
import httpx
from icalendar import Calendar

from app.config import settings

TEAMS_URL_RE = re.compile(r"https://teams\.microsoft\.com/[^\s<>\"']+", re.IGNORECASE)
GMEET_URL_RE = re.compile(r"https://meet\.google\.com/[a-z]{3}-[a-z]{4}-[a-z]{3}", re.IGNORECASE)


@dataclass
class RawCalendarEvent:
    external_id: str
    title: str
    start_time: datetime
    end_time: datetime
    platform: str
    join_url: str
    attendees: list[str]
    attendee_emails: list[str]
    description: str
    is_external: bool


def _to_utc_datetime(val) -> datetime:
    if isinstance(val, datetime):
        return val.astimezone(timezone.utc) if val.tzinfo else val.replace(tzinfo=timezone.utc)
    if isinstance(val, date):
        return datetime(val.year, val.month, val.day, tzinfo=timezone.utc)
    return datetime.now(timezone.utc)


def _detect_platform(description: str, location: str) -> tuple[str, str]:
    blob = f"{location}\n{description}"
    if m := TEAMS_URL_RE.search(blob):
        return "teams", m.group(0)
    if m := GMEET_URL_RE.search(blob):
        return "google_meet", m.group(0)
    if "teams" in blob.lower():
        return "teams", ""
    if "google meet" in blob.lower():
        return "google_meet", ""
    return "other", ""


def _has_external_attendee(emails: list[str]) -> bool:
    internal = settings.internal_email_domain.lower().strip()
    if not internal:
        return False
    return any(email and not email.lower().endswith(f"@{internal}") for email in emails)


def _parse_ics_bytes(raw_bytes: bytes) -> list[RawCalendarEvent]:
    cal = Calendar.from_ical(raw_bytes)
    events: list[RawCalendarEvent] = []

    for comp in cal.walk("VEVENT"):
        uid = str(comp.get("uid") or "")
        title = str(comp.get("summary") or "Untitled Meeting").strip()
        start_prop = comp.get("dtstart")
        end_prop = comp.get("dtend")
        if not start_prop:
            continue

        start_dt = _to_utc_datetime(start_prop.dt)
        end_dt = _to_utc_datetime(end_prop.dt) if end_prop else start_dt
        description = str(comp.get("description") or "").strip()
        location = str(comp.get("location") or "").strip()
        platform, join_url = _detect_platform(description, location)

        # icalendar returns None, a single vCalAddress, or a list
        raw_att = comp.get("attendee")
        att_list = [] if raw_att is None else (raw_att if isinstance(raw_att, list) else [raw_att])

        attendees, emails = [], []
        for att in att_list:
            email = str(att).replace("mailto:", "").replace("MAILTO:", "").strip()
            cn = str(att.params.get("CN", "")).strip() if hasattr(att, "params") else ""
            emails.append(email)
            attendees.append(f"{cn} <{email}>" if cn else email)

        events.append(
            RawCalendarEvent(
                external_id=uid or f"{title}-{start_dt.isoformat()}",
                title=title,
                start_time=start_dt,
                end_time=end_dt,
                platform=platform,
                join_url=join_url,
                attendees=attendees,
                attendee_emails=emails,
                description=description,
                is_external=_has_external_attendee(emails),
            )
        )

    events.sort(key=lambda e: e.start_time)
    return events


def load_calendar_events(source: str | None = None) -> list[RawCalendarEvent]:
    src = source or settings.resolved_calendar_source

    if src.startswith(("http://", "https://")):
        resp = httpx.get(src, timeout=15.0, follow_redirects=True)
        resp.raise_for_status()
        return _parse_ics_bytes(resp.content)

    path = Path(src)
    if not path.exists():
        raise FileNotFoundError(f"Calendar source not found: {path}")

    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        events = []
        for item in data:
            emails = item.get("attendee_emails", [])
            platform, join_url = _detect_platform(item.get("description", ""), item.get("join_url", ""))
            events.append(
                RawCalendarEvent(
                    external_id=item["external_id"],
                    title=item["title"],
                    start_time=datetime.fromisoformat(item["start_time"]).astimezone(timezone.utc),
                    end_time=datetime.fromisoformat(item["end_time"]).astimezone(timezone.utc),
                    platform=item.get("platform", platform),
                    join_url=item.get("join_url", join_url),
                    attendees=item.get("attendees", emails),
                    attendee_emails=emails,
                    description=item.get("description", ""),
                    is_external=_has_external_attendee(emails),
                )
            )
        return sorted(events, key=lambda e: e.start_time)

    return _parse_ics_bytes(path.read_bytes())