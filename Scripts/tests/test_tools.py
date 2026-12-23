import json

import pytest

from app import tools


@pytest.fixture
def status_file(tmp_path, monkeypatch):
    path = tmp_path / "status.json"
    path.write_text(json.dumps({"T001": {"status": "open", "assignee": "service-desk"}}))
    monkeypatch.setattr(tools, "MOCK_STATUS_FILE", path)


@pytest.fixture
def log_file(tmp_path, monkeypatch):
    path = tmp_path / "runtime" / "escalations.jsonl"
    monkeypatch.setattr(tools, "ESCALATION_LOG", path)
    return path


def test_status_found(status_file):
    result = tools.get_ticket_status.invoke({"ticket_id": "T001"})
    assert result["found"] is True
    assert result["status"] == "open"


def test_status_not_found(status_file):
    result = tools.get_ticket_status.invoke({"ticket_id": "T999"})
    assert result["found"] is False


def test_status_rejects_bad_id(status_file):
    with pytest.raises(Exception):
        tools.get_ticket_status.invoke({"ticket_id": "hello"})


def test_escalate_is_idempotent(log_file):
    args = {"ticket_id": "T010", "reason": "Account locked for security review"}
    first = tools.escalate_ticket.invoke(args)
    second = tools.escalate_ticket.invoke(args)
    assert first["already_escalated"] is False
    assert second["already_escalated"] is True
    assert len(log_file.read_text().splitlines()) == 1


def test_escalate_rejects_short_reason(log_file):
    with pytest.raises(Exception):
        tools.escalate_ticket.invoke({"ticket_id": "T010", "reason": "no"})


@pytest.mark.integration
# Needs Ollama running and the index built.
def test_search_kb_finds_password_article():
    result = tools.search_kb.invoke({"query": "i forgot my password"})
    assert result["results"][0]["article"] == "account_password_reset.md"