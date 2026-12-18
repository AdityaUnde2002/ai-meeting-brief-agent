from pathlib import Path
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BACKEND_ROOT.parent / ".env", BACKEND_ROOT / ".env"),
        extra="ignore",
        
    )

    llm_provider: Literal["ollama", "gemini", "openrouter"] = "ollama"

    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_model: str = "phi4-mini:latest"

    google_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    openrouter_api_key: str = ""
    openrouter_model: str = "google/gemini-2.5-flash"

    transcripts_dir: str = "sample_data"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    calendar_source: str = "sample_data/sample_calendar.ics"
    internal_email_domain: str = "company.com"

    alert_priority_threshold: int = 60
    teams_webhook_url: str = ""
    gchat_webhook_url: str = ""
    pushover_user: str = ""
    pushover_token: str = ""

    @property
    def data_dir(self) -> Path:
        path = BACKEND_ROOT / "data"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def sqlite_path(self) -> Path:
        return self.data_dir / "app.db"

    @property
    def chroma_dir(self) -> Path:
        path = self.data_dir / "chroma"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def resolved_transcripts_dir(self) -> Path:
        p = Path(self.transcripts_dir)
        return p if p.is_absolute() else (BACKEND_ROOT / p)

    @property
    def resolved_calendar_source(self) -> str:
        """Keep http(s) URLs as-is; resolve local paths relative to backend/."""
        if self.calendar_source.startswith(("http://", "https://")):
            return self.calendar_source
        p = Path(self.calendar_source)
        return str(p if p.is_absolute() else (BACKEND_ROOT / p))
settings = Settings()
