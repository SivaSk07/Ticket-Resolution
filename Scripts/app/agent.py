from typing import Annotated, Literal, TypedDict

import httpx
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.types import RetryPolicy
from pydantic import BaseModel

from app.config import MAX_AGENT_STEPS
from app.guardrails import check_confidence, check_input, check_tool_calls, redact_output  # NEW
from app.llm import get_llm
from app.tools import escalate_ticket, get_ticket_status, search_kb


class AgentState(TypedDict):
    ticket_id: str
    ticket_text: str
    category: str
    context: list
    messages: Annotated[list, add_messages]
    steps: int
    escalated: bool
    block_reason: str      # NEW: why a guardrail stopped the run ("" means no block)
    answer: str
    decision: str


class Classification(BaseModel):
    category: Literal[
        "Account access", "Network", "Email and calendar",
        "Hardware and printers", "Software", "Performance", "Other",
    ]


# ---------- Gate nodes (plain code) ----------

def guard_input(state: AgentState):  # NEW
    verdict = check_input(state["ticket_text"])
    return {"block_reason": "" if verdict.ok else verdict.reason}


def confidence_gate(state: AgentState):  # NEW
    verdict = check_confidence(state["context"])
    return {"block_reason": "" if verdict.ok else verdict.reason}


# ---------- Pipeline nodes ----------

def classify(state: AgentState):
    try:
        llm = get_llm().with_structured_output(Classification)
        result = llm.invoke([
            SystemMessage(content="Classify this IT support ticket into exactly one category."),
            HumanMessage(content=state["ticket_text"]),
        ])
        category = result.category if result else "Other"
    except Exception:
        category = "Other"
    return {"category": category}


def retrieve(state: AgentState):
    out = search_kb.invoke({"query": state["ticket_text"]})
    return {"context": out["results"]}


SYSTEM_PROMPT = """You are an IT support agent. Help the user using ONLY the knowledge base articles below.

Rules:
1. If an article matches the problem and none of its "Escalate if" conditions apply, reply with clear numbered steps for the user. Do not call any tool.
2. If an "Escalate if" condition applies, or no article fits, call escalate_ticket with a short reason. After the tool result arrives, tell the user a human will follow up.
3. Call get_ticket_status only if the user asks about an existing ticket.
4. Never invent steps that are not in the articles.

Ticket ID: {ticket_id}
Category: {category}

Knowledge base articles:
{articles}"""

ACTION_TOOLS = [get_ticket_status, escalate_ticket]


def _articles_block(context):
    if not context:
        return "No matching articles were found."
    return "\n\n".join(
        f"--- {c['article']} (match score {c['score']}) ---\n{c['content']}" for c in context
    )


def decide(state: AgentState):
    system = SYSTEM_PROMPT.format(
        ticket_id=state["ticket_id"],
        category=state["category"],
        articles=_articles_block(state["context"]),
    )
    llm = get_llm().bind_tools(ACTION_TOOLS)
    reply = llm.invoke([SystemMessage(content=system)] + state["messages"])
    return {"messages": [reply]}


tool_node = ToolNode(ACTION_TOOLS)


def act(state: AgentState):  # CHANGED: policy check before running tools
    last = state["messages"][-1]
    verdict = check_tool_calls(last.tool_calls)
    if not verdict.ok:
        return {"block_reason": verdict.reason}
    result = tool_node.invoke(state)
    escalated = state["escalated"] or any(
        m.name == "escalate_ticket" and m.status != "error" for m in result["messages"]
    )
    return {
        "messages": result["messages"],
        "steps": state["steps"] + 1,
        "escalated": escalated,
        "block_reason": "",
    }


def guard_escalate(state: AgentState):  # CHANGED: replaces limit_escalate, handles every block
    reason = state["block_reason"] or "Agent reached its step limit without resolving the ticket."
    priority = "high" if "injection" in reason.lower() else "normal"
    escalate_ticket.invoke({
        "ticket_id": state["ticket_id"],
        "reason": reason[:300],
        "priority": priority,
    })
    return {
        "escalated": True,
        "answer": "I could not resolve this automatically, so I passed it to a human engineer.",
    }


def _safe_escalate(ticket_id: str, reason: str) -> bool:  # NEW
    try:
        escalate_ticket.invoke({"ticket_id": ticket_id, "reason": reason})
        return True
    except Exception:
        return False


def respond(state: AgentState):  # CHANGED: output gate
    last = state["messages"][-1]
    answer = state["answer"] or (last.content if isinstance(last, AIMessage) else "")
    answer = redact_output(answer)
    if not answer.strip():
        ok = _safe_escalate(state["ticket_id"], "Agent produced no answer")
        return {
            "answer": "I could not produce an answer, so I passed this to a human engineer.",
            "decision": "escalated" if ok else "failed",
        }
    return {"answer": answer, "decision": "escalated" if state["escalated"] else "resolved"}


# ---------- Routers ----------

def blocked_or_continue(state: AgentState) -> Literal["blocked", "ok"]:  # NEW
    return "blocked" if state["block_reason"] else "ok"


def route_after_decide(state: AgentState) -> Literal["act", "limit", "respond"]:
    last = state["messages"][-1]
    if getattr(last, "tool_calls", None):
        return "limit" if state["steps"] >= MAX_AGENT_STEPS else "act"
    return "respond"


# ---------- Graph ----------

RETRY = RetryPolicy(  # CHANGED: explicit list of temporary errors
    max_attempts=3,
    retry_on=(ConnectionError, TimeoutError, httpx.TimeoutException, httpx.ConnectError),
)


def build_agent():
    graph = StateGraph(AgentState)

    graph.add_node("guard_input", guard_input)
    graph.add_node("classify", classify)
    graph.add_node("retrieve", retrieve, retry_policy=RETRY)
    graph.add_node("confidence_gate", confidence_gate)
    graph.add_node("decide", decide, retry_policy=RETRY)
    graph.add_node("act", act)
    graph.add_node("guard_escalate", guard_escalate)
    graph.add_node("respond", respond)

    graph.add_edge(START, "guard_input")
    graph.add_conditional_edges(
        "guard_input", blocked_or_continue, {"blocked": "guard_escalate", "ok": "classify"}
    )
    graph.add_edge("classify", "retrieve")
    graph.add_edge("retrieve", "confidence_gate")
    graph.add_conditional_edges(
        "confidence_gate", blocked_or_continue, {"blocked": "guard_escalate", "ok": "decide"}
    )
    graph.add_conditional_edges(
        "decide", route_after_decide,
        {"act": "act", "limit": "guard_escalate", "respond": "respond"},
    )
    graph.add_conditional_edges(
        "act", blocked_or_continue, {"blocked": "guard_escalate", "ok": "decide"}
    )
    graph.add_edge("guard_escalate", "respond")
    graph.add_edge("respond", END)
    return graph.compile()


agent = build_agent()


def initial_state(ticket_id: str, ticket_text: str) -> AgentState:
    return {
        "ticket_id": ticket_id,
        "ticket_text": ticket_text,
        "category": "",
        "context": [],
        "messages": [HumanMessage(content=f"Ticket {ticket_id}: {ticket_text}")],
        "steps": 0,
        "escalated": False,
        "block_reason": "",
        "answer": "",
        "decision": "",
    }


def _fallback_result(ticket_id: str, exc: Exception) -> dict:  # NEW
    escalated = _safe_escalate(ticket_id, f"Agent failed: {type(exc).__name__}")
    return {
        "ticket_id": ticket_id,
        "category": "",
        "decision": "escalated" if escalated else "failed",
        "answer": "Something went wrong, so this ticket was passed to a human engineer.",
        "steps": 0,
        "top_article": None,
        "top_score": None,
        "block_reason": "",
        "error": f"{type(exc).__name__}: {exc}",
    }


def run_ticket(ticket_id: str, ticket_text: str) -> dict:  # CHANGED: crash fallback
    try:
        final = agent.invoke(initial_state(ticket_id, ticket_text), config={"recursion_limit": 25})
    except Exception as exc:
        return _fallback_result(ticket_id, exc)
    top = final["context"][0] if final["context"] else {}
    return {
        "ticket_id": ticket_id,
        "category": final["category"],
        "decision": final["decision"],
        "answer": final["answer"],
        "steps": final["steps"],
        "top_article": top.get("article"),
        "top_score": top.get("score"),
        "block_reason": final["block_reason"],
        "error": None,
    }