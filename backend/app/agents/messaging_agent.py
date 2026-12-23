from datetime import datetime, timezone
import httpx
from sqlmodel import Session

from app.agents.base import BaseAgent
from app.config import settings
from app.models import Meeting, MeetingBrief


class MessagingAgent(BaseAgent):
    name = "Messaging Agent"
    color = "rose"

    def notify(
        self, meeting: Meeting, brief: MeetingBrief, session: Session
    ) -> tuple[bool, str]:
        self.log(
            f"Dispatching high-priority brief alert for '{meeting.title}' ({brief.priority_score}/100)"
        )

        notified = False
        channel = "console"

        if settings.teams_webhook_url:
            channel = "teams"
            notified = self._send_teams(meeting, brief)
        elif settings.gchat_webhook_url:
            channel = "gchat"
            notified = self._send_gchat(meeting, brief)
        elif settings.pushover_user and settings.pushover_token:
            channel = "pushover"
            notified = self._send_pushover(meeting, brief)

        if not notified:
            channel = "console"
            notified = True
            self.log(
                f"[Console Alert] {meeting.title} | Priority {brief.priority_score}/100 ({brief.priority_level.upper()}) | "
                f"Recap: {brief.recap[:140]}"
            )
        else:
            self.log(f"Alert delivered via {channel} for '{meeting.title}'")

        brief.notified = notified
        brief.notification_channel = channel
        brief.updated_at = datetime.now(timezone.utc)
        session.add(brief)
        session.commit()
        session.refresh(brief)
        return notified, channel

    def _send_teams(self, meeting: Meeting, brief: MeetingBrief) -> bool:
        payload = {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": {
                        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                        "type": "AdaptiveCard",
                        "version": "1.4",
                        "body": [
                            {
                                "type": "TextBlock",
                                "size": "Medium",
                                "weight": "Bolder",
                                "text": f"Pre-Meeting Brief: {meeting.title}",
                            },
                            {
                                "type": "TextBlock",
                                "isSubtle": True,
                                "text": f"Priority: {brief.priority_score}/100 ({brief.priority_level.upper()}) | Platform: {meeting.platform}",
                            },
                            {"type": "TextBlock", "wrap": True, "text": brief.recap},
                            {
                                "type": "TextBlock",
                                "wrap": True,
                                "text": f"**Proposed Agenda**\n{brief.agenda_markdown}",
                            },
                        ],
                    },
                }
            ],
        }
        try:
            resp = httpx.post(settings.teams_webhook_url, json=payload, timeout=10.0)
            resp.raise_for_status()
            return True
        except Exception as exc:
            self.log(f"Teams webhook failed ({exc}); falling back to console alert")
            return False

    def _send_gchat(self, meeting: Meeting, brief: MeetingBrief) -> bool:
        text = (
            f"*Pre-Meeting Brief: {meeting.title}*\n"
            f"Priority: {brief.priority_score}/100 ({brief.priority_level.upper()})\n\n"
            f"*Recap:* {brief.recap}\n\n"
            f"*Proposed Agenda:*\n{brief.agenda_markdown}"
        )
        try:
            resp = httpx.post(settings.gchat_webhook_url, json={"text": text}, timeout=10.0)
            resp.raise_for_status()
            return True
        except Exception as exc:
            self.log(f"Google Chat webhook failed ({exc}); falling back to console alert")
            return False

    def _send_pushover(self, meeting: Meeting, brief: MeetingBrief) -> bool:
        try:
            resp = httpx.post(
                "https://api.pushover.net/1/messages.json",
                data={
                    "token": settings.pushover_token,
                    "user": settings.pushover_user,
                    "title": f"Prep Brief ({brief.priority_score}/100): {meeting.title}",
                    "message": f"{brief.recap}\n\n{brief.agenda_markdown}"[:1000],
                },
                timeout=10.0,
            )
            resp.raise_for_status()
            return True
        except Exception as exc:
            self.log(f"Pushover alert failed ({exc}); falling back to console alert")
            return False
