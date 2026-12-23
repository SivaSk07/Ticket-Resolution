from typing import TypedDict

import pytest
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

from app import agent as agent_module
from app import tools


class S(TypedDict):
    value: str


def _graph_with_flaky_node(fail_times):
    calls = {"n": 0}

    def flaky(state):
        calls["n"] += 1
        if calls["n"] <= fail_times:
            raise ConnectionError("temporary")
        return {"value": "ok"}

    graph = StateGraph(S)
    graph.add_node(
        "flaky", flaky,
        retry_policy=RetryPolicy(max_attempts=3, initial_interval=0.01, jitter=False,
                                 retry_on=(ConnectionError,)),
    )
    graph.add_edge(START, "flaky")
    graph.add_edge("flaky", END)
    return graph.compile(), calls


def test_retry_recovers_from_one_failure():
    app, calls = _graph_with_flaky_node(fail_times=1)
    assert app.invoke({"value": ""})["value"] == "ok"
    assert calls["n"] == 2


def test_retry_gives_up_after_three_attempts():
    app, calls = _graph_with_flaky_node(fail_times=99)
    with pytest.raises(ConnectionError):
        app.invoke({"value": ""})
    assert calls["n"] == 3


class BrokenAgent:
    def invoke(self, *args, **kwargs):
        raise ConnectionError("ollama is down")


def test_crash_is_escalated_not_lost(tmp_path, monkeypatch):
    log = tmp_path / "escalations.jsonl"
    monkeypatch.setattr(tools, "ESCALATION_LOG", log)
    monkeypatch.setattr(agent_module, "agent", BrokenAgent())

    result = agent_module.run_ticket("T200", "vpn is down")

    assert result["decision"] == "escalated"
    assert "ConnectionError" in result["error"]
    assert len(log.read_text().splitlines()) == 1