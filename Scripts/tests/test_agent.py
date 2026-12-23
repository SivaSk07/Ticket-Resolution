from langchain_core.messages import AIMessage

from app.agent import route_after_decide
from app.config import MAX_AGENT_STEPS

from app.agent import blocked_or_continue


def _tool_call_message():
    return AIMessage(
        content="",
        tool_calls=[{"name": "escalate_ticket", "args": {}, "id": "call_1"}],
    )


def test_final_answer_goes_to_respond():
    state = {"messages": [AIMessage(content="Here are the steps")], "steps": 0}
    assert route_after_decide(state) == "respond"


def test_tool_call_goes_to_act():
    state = {"messages": [_tool_call_message()], "steps": 0}
    assert route_after_decide(state) == "act"


def test_tool_call_at_step_limit_goes_to_limit():
    state = {"messages": [_tool_call_message()], "steps": MAX_AGENT_STEPS}
    assert route_after_decide(state) == "limit"



def test_block_reason_routes_to_blocked():
    assert blocked_or_continue({"block_reason": "No article matched"}) == "blocked"


def test_no_block_reason_continues():
    assert blocked_or_continue({"block_reason": ""}) == "ok"