from datetime import datetime, timezone
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.agents.base import BaseAgent
from app.models import ActionItem, Meeting
from app.services.llm_client import get_chat_model
from app.services.vector_store import vector_store


class ExtractedItem(BaseModel):
    owner: str = Field(default="Unassigned", description="Person responsible for the task")
    task: str = Field(description="Short, clear description of the task")
    due_date: str = Field(default="", description="Deadline if mentioned, else empty string")
    source_file: str = Field(default="", description="Exact transcript filename from the excerpt")


class LLMContextExtraction(BaseModel):
    """Structured schema enforced by LangChain .with_structured_output()."""

    recap: str = Field(description="2-3 sentence summary of where this project/topic left off.")
    pending_items: list[ExtractedItem] = Field(
        default_factory=list,
        description="Tasks that are STILL open/unfinished after reading all excerpts chronologically.",
    )
    resolved_items: list[ExtractedItem] = Field(
        default_factory=list,
        description="Tasks that were completed, uploaded, verified, or unblocked in a newer excerpt.",
    )


class ContextAnalysis(BaseModel):
    meeting_id: int
    meeting_title: str
    recap: str
    pending_items: list[ExtractedItem] = Field(default_factory=list)
    resolved_items: list[ExtractedItem] = Field(default_factory=list)
    citations: list[str] = Field(default_factory=list)


PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        "You are a precise meeting-context analyst.\n"
        "Use ONLY facts explicitly stated in the transcript excerpts. Never invent tasks or names.\n"
        "Pay close attention to chronological order: if a NEWER transcript states that a task from "
        "an OLDER transcript is finished, uploaded, verified, or unblocked, put it ONLY in "
        "resolved_items and DO NOT include it in pending_items.\n"
        "Always copy the exact filename from the excerpt into source_file.",
    ),
    (
        "human",
        "UPCOMING MEETING:\n"
        "Title: {title}\n"
        "Project: {project}\n"
        "Attendees: {attendees}\n"
        "Agenda/Description: {description}\n\n"
        "PAST TRANSCRIPT EXCERPTS (chronological):\n{context_text}",
    ),
])


class ContextRAGAgent(BaseAgent):
    name = "Context RAG Agent"
    color = "blue"

    def analyze(self, meeting: Meeting, session: Session, top_k: int = 6) -> ContextAnalysis:
        self.log(f"Retrieving past transcript context for '{meeting.title}'")

        query = f"{meeting.title} {meeting.project_hint} {meeting.description} {meeting.attendees}"
        raw_hits = vector_store.search(query, n_results=top_k)
        hits = [h for h in raw_hits if h["distance"] < 1.35]

        if not hits:
            self.log(f"No past transcript context found for '{meeting.title}'")
            return ContextAnalysis(
                meeting_id=meeting.id,
                meeting_title=meeting.title,
                recap="No prior meeting transcripts matched this meeting yet.",
            )

        # Sort chronologically by filename (e.g. 2026-12-08 before 2026-12-15)
        hits.sort(key=lambda h: (h["metadata"].get("filename", ""), h["metadata"].get("chunk_index", 0)))

        citations = sorted({h["metadata"].get("filename", "unknown") for h in hits})
        context_text = "\n\n".join(
            f"--- FILE: {h['metadata'].get('filename')} | PROJECT: {h['metadata'].get('project')} ---\n{h['text']}"
            for h in hits
        )

        # LangChain LCEL chain: Prompt -> LLM with Pydantic structured output
        self.log(f"Running LangChain structured extraction on {len(hits)} chunk(s)")
        llm = get_chat_model(temperature=0.1).with_structured_output(LLMContextExtraction)
        chain = PROMPT | llm

        result: LLMContextExtraction = chain.invoke({
            "title": meeting.title,
            "project": meeting.project_hint,
            "attendees": meeting.attendees,
            "description": meeting.description,
            "context_text": context_text,
        })

        self._save_pending_items(session, meeting, result.pending_items)
        meeting.last_analyzed_at = datetime.now(timezone.utc)
        session.add(meeting)
        session.commit()

        self.log(
            f"Found {len(result.pending_items)} pending and {len(result.resolved_items)} resolved item(s)"
        )
        return ContextAnalysis(
            meeting_id=meeting.id,
            meeting_title=meeting.title,
            recap=result.recap,
            pending_items=result.pending_items,
            resolved_items=result.resolved_items,
            citations=citations,
        )

    def _save_pending_items(
        self, session: Session, meeting: Meeting, pending: list[ExtractedItem]
    ) -> None:
        existing_items = session.exec(
            select(ActionItem).where(ActionItem.meeting_id == meeting.id)
        ).all()
        existing_keys = {(a.owner.lower().strip(), a.task.lower().strip()) for a in existing_items}

        for item in pending:
            key = (item.owner.lower().strip(), item.task.lower().strip())
            if key in existing_keys:
                continue
            session.add(
                ActionItem(
                    meeting_id=meeting.id,
                    project=meeting.project_hint,
                    owner=item.owner,
                    task=item.task,
                    due_date=item.due_date,
                    status="open",
                    source_file=item.source_file,
                )
            )
        session.commit()
