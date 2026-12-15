from datetime import datetime, timezone
from typing import Optional
from sqlmodel import Field, SQLModel


class IngestedFile(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    filename: str = Field(index=True)
    filepath: str
    file_hash: str = Field(index=True)
    project: str = "General"
    speakers: str = ""  # comma-separated speaker list
    chunk_count: int = 0
    ingested_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    class Meeting(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    external_id: str = Field(index=True, unique=True)  # UID from .ics / JSON
    title: str
    start_time: datetime
    end_time: datetime
    platform: str = "other"  # "teams" | "google_meet" | "other"
    join_url: str = ""
    attendees: str = ""      # comma-separated "Name <email>"
    description: str = ""
    project_hint: str = "General"
    is_external: bool = False
    last_analyzed_at: Optional[datetime] = None


class ActionItem(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    meeting_id: Optional[int] = Field(default=None, foreign_key="meeting.id", index=True)
    project: str = "General"
    owner: str
    task: str
    due_date: str = ""
    status: str = "open"     # "open" | "completed"
    source_file: str = ""    # citation to the exact transcript file
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))