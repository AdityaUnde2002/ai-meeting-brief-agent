from urllib.parse import quote_plus
import feedparser
from pydantic import BaseModel

from app.agents.base import BaseAgent
from app.models import Meeting


class NewsItem(BaseModel):
    title: str
    published: str = ""
    link: str = ""


class ExternalIntelAgent(BaseAgent):
    name = "External Intel Agent"
    color = "purple"

    def fetch(self, meeting: Meeting, max_items: int = 3) -> list[NewsItem]:
        query = f"{meeting.project_hint} {meeting.title.split('&')[0]}".strip()
        self.log(f"Fetching public RSS news for external meeting query: '{query}'")
        url = f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=en-US&gl=US&ceid=US:en"

        try:
            feed = feedparser.parse(url)
            items: list[NewsItem] = []
            for entry in feed.entries[:max_items]:
                items.append(
                    NewsItem(
                        title=getattr(entry, "title", "").strip(),
                        published=getattr(entry, "published", "").strip(),
                        link=getattr(entry, "link", "").strip(),
                    )
                )
            self.log(f"Found {len(items)} external news item(s)")
            return items
        except Exception as exc:
            self.log(f"External RSS lookup skipped ({exc})")
            return []
