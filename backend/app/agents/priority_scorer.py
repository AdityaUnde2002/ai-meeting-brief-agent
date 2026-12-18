from pydantic import BaseModel, Field

from app.agents.base import BaseAgent
from app.agents.context_rag import ContextAnalysis
from app.models import Meeting

HIGH_STAKES_KEYWORDS = {
    "review",
    "kickoff",
    "freeze",
    "launch",
    "sign-off",
    "blocker",
    "escalation",
    "budget",
    "architecture",
    "q1",
    "q2",
    "q3",
    "q4",
    "client",
}


class PriorityResult(BaseModel):
    score: int = Field(ge=0, le=100)
    level: str  # "high" | "medium" | "low"
    reasons: list[str] = Field(default_factory=list)


class PriorityScorerAgent(BaseAgent):
    name = "Priority Scorer Agent"
    color = "amber"

    def score(self, meeting: Meeting, context: ContextAnalysis) -> PriorityResult:
        score = 20
        reasons: list[str] = []

        if meeting.is_external:
            score += 25
            reasons.append("External stakeholder / client attending (+25)")

        pending_count = len(context.pending_items)
        if pending_count > 0:
            pts = min(35, pending_count * 15)
            score += pts
            reasons.append(f"{pending_count} open action item(s) carried over (+{pts})")

        if context.citations:
            score += 10
            reasons.append(f"Matched {len(context.citations)} past transcript(s) (+10)")

        attendee_count = len([a for a in meeting.attendees.split(",") if a.strip()])
        if attendee_count >= 3:
            score += 10
            reasons.append(f"{attendee_count} attendees (+10)")

        blob = f"{meeting.title} {meeting.description}".lower()
        matched_kw = [kw for kw in HIGH_STAKES_KEYWORDS if kw in blob]
        if matched_kw:
            score += 5
            reasons.append(f"High-stakes keywords: {', '.join(matched_kw[:3])} (+5)")

        score = min(100, score)
        level = "high" if score >= 60 else ("medium" if score >= 40 else "low")
        if not reasons:
            reasons.append("Routine internal check-in with no open blockers")

        self.log(f"Scored '{meeting.title}': {score}/100 ({level.upper()})")
        return PriorityResult(score=score, level=level, reasons=reasons)
