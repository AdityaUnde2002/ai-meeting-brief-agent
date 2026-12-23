from typing import TypedDict
from langgraph.graph import END, START, StateGraph
from sqlmodel import Session

from app.agents.brief_synthesizer import BriefSynthesizerAgent
from app.agents.context_rag import ContextAnalysis, ContextRAGAgent
from app.agents.external_intel import ExternalIntelAgent, NewsItem
from app.agents.messaging_agent import MessagingAgent
from app.agents.priority_scorer import PriorityResult, PriorityScorerAgent
from app.config import settings
from app.models import Meeting, MeetingBrief


class PrepState(TypedDict, total=False):
    meeting: Meeting
    session: Session
    context: ContextAnalysis
    priority: PriorityResult
    external_news: list[NewsItem]
    brief: MeetingBrief
    notified: bool
    notification_channel: str


_context_rag = ContextRAGAgent()
_priority_scorer = PriorityScorerAgent()
_external_intel = ExternalIntelAgent()
_brief_synthesizer = BriefSynthesizerAgent()
_messaging_agent = MessagingAgent()


def context_rag_node(state: PrepState) -> dict:
    context = _context_rag.analyze(state["meeting"], state["session"])
    return {"context": context, "external_news": []}


def priority_scorer_node(state: PrepState) -> dict:
    priority = _priority_scorer.score(state["meeting"], state["context"])
    return {"priority": priority}


def external_intel_node(state: PrepState) -> dict:
    news = _external_intel.fetch(state["meeting"])
    return {"external_news": news}


def brief_synthesizer_node(state: PrepState) -> dict:
    brief = _brief_synthesizer.synthesize(
        meeting=state["meeting"],
        context=state["context"],
        priority=state["priority"],
        external_news=state.get("external_news", []),
        session=state["session"],
    )
    return {"brief": brief}


def notify_user_node(state: PrepState) -> dict:
    notified, channel = _messaging_agent.notify(
        meeting=state["meeting"],
        brief=state["brief"],
        session=state["session"],
    )
    return {"notified": notified, "notification_channel": channel}


def _route_after_priority(state: PrepState) -> str:
    return "external_intel" if state["meeting"].is_external else "brief_synthesizer"


def _route_after_brief(state: PrepState) -> str:
    if state["priority"].score >= settings.alert_priority_threshold:
        return "notify_user"
    return "end"


builder = StateGraph(PrepState)
builder.add_node("context_rag", context_rag_node)
builder.add_node("priority_scorer", priority_scorer_node)
builder.add_node("external_intel", external_intel_node)
builder.add_node("brief_synthesizer", brief_synthesizer_node)
builder.add_node("notify_user", notify_user_node)

builder.add_edge(START, "context_rag")
builder.add_edge("context_rag", "priority_scorer")
builder.add_conditional_edges(
    "priority_scorer",
    _route_after_priority,
    {
        "external_intel": "external_intel",
        "brief_synthesizer": "brief_synthesizer",
    },
)
builder.add_edge("external_intel", "brief_synthesizer")
builder.add_conditional_edges(
    "brief_synthesizer",
    _route_after_brief,
    {
        "notify_user": "notify_user",
        "end": END,
    },
)
builder.add_edge("notify_user", END)

prep_graph = builder.compile()


def run_prep_graph(meeting: Meeting, session: Session) -> MeetingBrief:
    final_state = prep_graph.invoke({"meeting": meeting, "session": session})
    return final_state["brief"]


def get_graph_mermaid() -> str:
    return prep_graph.get_graph().draw_mermaid()
