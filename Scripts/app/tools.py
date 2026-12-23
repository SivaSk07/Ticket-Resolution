import json
import threading
from datetime import datetime, timezone
from typing import Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.config import ESCALATION_LOG, KB_DIR, MOCK_STATUS_FILE
from app.rag import search_articles

TICKET_ID_PATTERN = r"^T\d{3,6}$"
_ESCALATION_LOCK = threading.Lock()


class SearchKBInput(BaseModel):
    query: str = Field(min_length=3, description="The user's problem in plain words.")


class TicketStatusInput(BaseModel):
    ticket_id: str = Field(pattern=TICKET_ID_PATTERN, description="Ticket ID such as T001.")


class EscalateInput(BaseModel):
    ticket_id: str = Field(pattern=TICKET_ID_PATTERN, description="Ticket ID such as T001.")
    reason: str = Field(min_length=5, description="Why a human is needed, in one or two sentences.")
    priority: Literal["low", "normal", "high"] = "normal"


@tool(args_schema=SearchKBInput)
def search_kb(query: str) -> dict:
    """Search the IT knowledge base for fix guides that match a problem description.
    Returns up to two articles with their full text and a similarity score between 0 and 1.
    Each article lists resolution steps and the conditions under which a human must take over.
    Use this first for any new support request."""
    results = []
    for hit in search_articles(query, k=2):
        article = (KB_DIR / hit["source"]).read_text(encoding="utf-8")
        results.append({"article": hit["source"], "score": hit["score"], "content": article})
    return {"results": results}


@tool(args_schema=TicketStatusInput)
def get_ticket_status(ticket_id: str) -> dict:
    """Look up the current status and assignee of an existing support ticket by its ID.
    Use this only when the user asks about the progress of a ticket they already raised.
    Returns found=false if the ticket ID does not exist."""
    records = json.loads(MOCK_STATUS_FILE.read_text(encoding="utf-8"))
    record = records.get(ticket_id)
    if record is None:
        return {"found": False, "ticket_id": ticket_id}
    return {"found": True, "ticket_id": ticket_id, **record}


def _read_escalations():
    if not ESCALATION_LOG.exists():
        return []
    lines = ESCALATION_LOG.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


@tool(args_schema=EscalateInput)
def escalate_ticket(ticket_id: str, reason: str, priority: str = "normal") -> dict:
    """Hand a ticket to a human support engineer and record the reason.
    Use this when the knowledge base article says to escalate, when no article matches
    the problem, or when the request involves security, data loss, or hardware damage.
    Calling it twice for the same ticket does not create a duplicate."""
    with _ESCALATION_LOCK:
        for entry in _read_escalations():
            if entry["ticket_id"] == ticket_id:
                return {**entry, "already_escalated": True}

        entry = {
            "ticket_id": ticket_id,
            "reason": reason,
            "priority": priority,
            "escalated_at": datetime.now(timezone.utc).isoformat(),
        }
        ESCALATION_LOG.parent.mkdir(parents=True, exist_ok=True)
        with ESCALATION_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        return {**entry, "already_escalated": False}
    

TOOLS = [search_kb, get_ticket_status, escalate_ticket]