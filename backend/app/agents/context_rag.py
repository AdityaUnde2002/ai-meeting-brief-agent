from datetime import datetime, timezone
from typing import Literal
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.agents.base import BaseAgent
from app.models import ActionItem, Meeting
from app.services.llm_client import get_chat_model
from app.services.vector_store import vector_store


class ExtractedItem(BaseModel):
    owner: str = Field(description="Full name of the person responsible (from the speaker/transcript)")
    task: str = Field(description="Short, clear description of the task")
    status: Literal["pending", "resolved"] = Field(
        description="'pending' if still open/unfinished/newly assigned; 'resolved' ONLY if a transcript says it is finished/uploaded/verified/unblocked"
    )
    due_date: str = Field(default="", description="Deadline if mentioned, else empty string")
    source_file: str = Field(default="", description="Exact filename from the excerpt")


class LLMContextExtraction(BaseModel):
    """Flat schema that small local models classify much more accurately."""

    recap: str = Field(
        description="2-3 sentence summary of project progress from the transcripts. Do NOT copy the meeting title."
    )
    items: list[ExtractedItem] = Field(
        default_factory=list,
        description="Every task/commitment mentioned in the excerpts, with owner and current status.",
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
        "Read the past transcript excerpts in chronological order (oldest first, newest last).\n"
        "Extract EVERY action item or commitment with:\n"
        "- owner: the exact person's name from the transcript (never say 'Unassigned' if a name is stated).\n"
        "- status: 'resolved' ONLY if a transcript explicitly says it is done, finished, shipped, uploaded, verified, or unblocked; otherwise 'pending'.\n"
        "- source_file: the exact filename shown in the excerpt header.\n\n"
        "Example:\n"
        "FILE: demo_2026-12-01.vtt -> 'Maya: Sam, please share the API keys. Sam: Will do. Maya: Also Nina, write the test plan.'\n"
        "FILE: demo_2026-12-08.vtt -> 'Sam: I uploaded the API keys yesterday. Nina: Test plan is still pending.'\n"
        "Expected items:\n"
        "- owner='Sam', task='Share/upload API keys', status='resolved', source_file='demo_2026-12-08.vtt'\n"
        "- owner='Nina', task='Write the test plan', status='pending', source_file='demo_2026-12-08.vtt'\n\n"
        "Use ONLY facts from the excerpts. Never invent tasks or people.",
    ),
    (
        "human",
        "UPCOMING MEETING: {title} (Project: {project})\n"
        "ATTENDEES: {attendees}\n"
        "AGENDA: {description}\n\n"
        "PAST TRANSCRIPTS (oldest to newest):\n{context_text}",
    ),
])


class ContextRAGAgent(BaseAgent):
    name = "Context RAG Agent"
    color = "blue"

    def analyze(self, meeting: Meeting, session: Session, top_k: int = 6) -> ContextAnalysis:
        self.log(f"Retrieving past transcript context for '{meeting.title}'")

        query = f"{meeting.title} {meeting.project_hint} {meeting.description}"
        raw_hits = vector_store.search(query, n_results=top_k, project=meeting.project_hint)

        # Tighter threshold prevents unrelated projects from leaking into generic meetings
        hits = [h for h in raw_hits if h["distance"] < 1.25]

        if not hits:
            self.log(f"No past transcript context found for '{meeting.title}'")
            return ContextAnalysis(
                meeting_id=meeting.id,
                meeting_title=meeting.title,
                recap="No prior meeting transcripts matched this meeting yet.",
            )

        hits.sort(key=lambda h: (h["metadata"].get("filename", ""), h["metadata"].get("chunk_index", 0)))
        citations = sorted({h["metadata"].get("filename", "unknown") for h in hits})
        context_text = "\n\n".join(
            f"--- FILE: {h['metadata'].get('filename')} | PROJECT: {h['metadata'].get('project')} ---\n{h['text']}"
            for h in hits
        )

        self.log(f"Running LangChain structured extraction on {len(hits)} chunk(s) from {citations}")
        llm = get_chat_model(temperature=0.0).with_structured_output(LLMContextExtraction)
        result: LLMContextExtraction = (PROMPT | llm).invoke({
            "title": meeting.title,
            "project": meeting.project_hint,
            "attendees": meeting.attendees,
            "description": meeting.description,
            "context_text": context_text,
        })

        pending = [i for i in result.items if i.status == "pending"]
        resolved = [i for i in result.items if i.status == "resolved"]

        self._save_pending_items(session, meeting, pending)
        meeting.last_analyzed_at = datetime.now(timezone.utc)
        session.add(meeting)
        session.commit()

        self.log(f"Found {len(pending)} pending and {len(resolved)} resolved item(s)")
        return ContextAnalysis(
            meeting_id=meeting.id,
            meeting_title=meeting.title,
            recap=result.recap,
            pending_items=pending,
            resolved_items=resolved,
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
