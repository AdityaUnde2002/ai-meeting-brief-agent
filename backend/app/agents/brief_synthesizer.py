from datetime import datetime, timezone
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.agents.base import BaseAgent
from app.agents.context_rag import ContextAnalysis
from app.agents.external_intel import NewsItem
from app.agents.priority_scorer import PriorityResult
from app.models import Meeting, MeetingBrief
from app.services.llm_client import get_chat_model


class LLMBriefDraft(BaseModel):
    proposed_agenda: list[str] = Field(
        default_factory=list,
        description="3-5 concise, time-boxed agenda items tailored to pending items and the meeting description.",
    )
    talking_points: list[str] = Field(
        default_factory=list,
        description="3 sharp questions or talking points to bring to the meeting.",
    )


BRIEF_PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        "You are an executive pre-meeting preparation assistant.\n"
        "Using ONLY the provided meeting details, recap, pending items, and optional news:\n"
        "1. Write 3-5 concise, time-boxed agenda items (e.g. '10m — Review rollback runbook status with Aditya').\n"
        "2. Write 3 sharp questions or talking points to resolve open items or align decisions.\n"
        "Never invent facts or tasks not grounded in the context.",
    ),
    (
        "human",
        "MEETING: {title} ({project})\n"
        "ATTENDEES: {attendees}\n"
        "DESCRIPTION: {description}\n\n"
        "CONTEXT RECAP:\n{recap}\n\n"
        "PENDING ITEMS:\n{pending_text}\n\n"
        "RECENTLY RESOLVED:\n{resolved_text}\n\n"
        "EXTERNAL NEWS:\n{news_text}",
    ),
])


class BriefSynthesizerAgent(BaseAgent):
    name = "Brief Synthesizer Agent"
    color = "emerald"

    def synthesize(
        self,
        meeting: Meeting,
        context: ContextAnalysis,
        priority: PriorityResult,
        external_news: list[NewsItem],
        session: Session,
    ) -> MeetingBrief:
        self.log(f"Synthesizing 1-page pre-meeting brief for '{meeting.title}'")

        pending_lines = [
            f"- **{i.owner}**: {i.task}"
            + (f" *(Due: {i.due_date})*" if i.due_date else "")
            + (f" (`{i.source_file}`)" if i.source_file else "")
            for i in context.pending_items
        ]
        resolved_lines = [
            f"- **{i.owner}**: {i.task}"
            + (f" (`{i.source_file}`)" if i.source_file else "")
            for i in context.resolved_items
        ]
        news_lines = [
            f"- [{n.title}]({n.link})" + (f" ({n.published})" if n.published else "")
            if n.link
            else f"- {n.title}"
            for n in external_news
        ]

        draft = self._generate_draft(
            meeting=meeting,
            context=context,
            pending_text="\n".join(pending_lines) or "None",
            resolved_text="\n".join(resolved_lines) or "None",
            news_text="\n".join(news_lines) or "None",
        )

        agenda_md = "\n".join(f"{idx}. {item}" for idx, item in enumerate(draft.proposed_agenda, start=1))
        talking_md = "\n".join(f"- {item}" for item in draft.talking_points)
        external_md = "\n".join(news_lines)
        citations_str = ", ".join(context.citations)

        sections = [
            f"# {meeting.title}",
            f"**Priority:** {priority.score}/100 ({priority.level.upper()})  |  "
            f"**Platform:** {meeting.platform.replace('_', ' ').title()}",
            "",
            "## Context Snapshot",
            context.recap or "No prior context available.",
            "",
            "## Pending Action Items",
            "\n".join(pending_lines) if pending_lines else "- No open action items carried over.",
        ]
        if resolved_lines:
            sections += ["", "## Recently Resolved", "\n".join(resolved_lines)]
        sections += [
            "",
            "## Proposed Agenda",
            agenda_md,
            "",
            "## Smart Questions & Talking Points",
            talking_md,
        ]
        if external_md:
            sections += ["", "## External Signals", external_md]
        if citations_str:
            sections += ["", f"**Sources:** {citations_str}"]

        full_md = "\n".join(sections)

        existing = session.exec(
            select(MeetingBrief).where(MeetingBrief.meeting_id == meeting.id)
        ).first()

        now = datetime.now(timezone.utc)
        if existing:
            brief = existing
        else:
            brief = MeetingBrief(meeting_id=meeting.id)
            session.add(brief)

        brief.priority_score = priority.score
        brief.priority_level = priority.level
        brief.priority_reasons = "; ".join(priority.reasons)
        brief.recap = context.recap
        brief.agenda_markdown = agenda_md
        brief.talking_points_markdown = talking_md
        brief.external_intel_markdown = external_md
        brief.full_brief_markdown = full_md
        brief.citations = citations_str
        brief.notified = False
        brief.notification_channel = "skipped"
        brief.updated_at = now

        session.commit()
        session.refresh(brief)
        self.log(f"Saved 1-page brief for '{meeting.title}' (score {priority.score}/100)")
        return brief

    def _generate_draft(
        self,
        meeting: Meeting,
        context: ContextAnalysis,
        pending_text: str,
        resolved_text: str,
        news_text: str,
    ) -> LLMBriefDraft:
        try:
            llm = get_chat_model(temperature=0.2).with_structured_output(LLMBriefDraft)
            draft: LLMBriefDraft = (BRIEF_PROMPT | llm).invoke({
                "title": meeting.title,
                "project": meeting.project_hint,
                "attendees": meeting.attendees,
                "description": meeting.description,
                "recap": context.recap,
                "pending_text": pending_text,
                "resolved_text": resolved_text,
                "news_text": news_text,
            })
            if draft and draft.proposed_agenda and draft.talking_points:
                return draft
            self.log("LLM returned empty agenda/talking points; using deterministic brief fallback")
        except Exception as exc:
            self.log(f"LLM brief draft skipped ({exc}); using deterministic brief fallback")

        return self._fallback_draft(meeting, context)

    def _fallback_draft(self, meeting: Meeting, context: ContextAnalysis) -> LLMBriefDraft:
        agenda = ["5m — Quick status recap & alignment on goals"]
        for item in context.pending_items[:3]:
            agenda.append(f"10m — Follow up with {item.owner}: {item.task}")
        if not context.pending_items and meeting.description:
            agenda.append(f"15m — Walk through agenda: {meeting.description.splitlines()[0][:90]}")
        agenda.append("5m — Confirm owners, deadlines, and next steps")

        talking_points = []
        if context.pending_items:
            first = context.pending_items[0]
            talking_points.append(
                f"What support or sign-off does {first.owner} need to close '{first.task}'?"
            )
        if meeting.is_external:
            talking_points.append("Are there any client dependencies or dates at risk before the next milestone?")
        talking_points.append("What decisions must be locked in before this call ends?")
        if len(talking_points) < 3:
            talking_points.append("Any blockers or risks introduced since the last meeting?")

        return LLMBriefDraft(proposed_agenda=agenda, talking_points=talking_points[:3])
