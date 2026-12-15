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