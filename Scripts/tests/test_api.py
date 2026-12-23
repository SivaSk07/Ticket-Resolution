import threading

import pytest
from fastapi.testclient import TestClient

from app import main as main_module

client = TestClient(main_module.app)

FAKE_RESULT = {
    "ticket_id": "T123456", "category": "Account access", "decision": "resolved",
    "answer": "1. Open the portal", "steps": 0, "top_article": "account_password_reset.md",
    "top_score": 0.71, "block_reason": "", "error": None,
}


@pytest.fixture
def fake_agent(monkeypatch):
    calls = []

    def fake(ticket_id, text):
        calls.append((ticket_id, text))
        return dict(FAKE_RESULT, ticket_id=ticket_id)

    monkeypatch.setattr(main_module, "run_ticket", fake)
    return calls


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_ask_returns_structured_answer(fake_agent):
    response = client.post("/ask", json={"text": "cant log in"})
    assert response.status_code == 200
    body = response.json()
    assert body["decision"] == "resolved"
    assert body["ticket_id"].startswith("T")
    assert "block_reason" not in body
    assert "X-Request-ID" in response.headers


def test_ask_uses_supplied_ticket_id(fake_agent):
    client.post("/ask", json={"ticket_id": "T777", "text": "vpn down"})
    assert fake_agent[0][0] == "T777"


def test_empty_text_rejected(fake_agent):
    assert client.post("/ask", json={"text": ""}).status_code == 422
    assert fake_agent == []


def test_bad_ticket_id_rejected(fake_agent):
    assert client.post("/ask", json={"ticket_id": "abc", "text": "x"}).status_code == 422


def test_failed_run_returns_503(monkeypatch):
    monkeypatch.setattr(main_module, "run_ticket", lambda *a: dict(FAKE_RESULT, decision="failed"))
    assert client.post("/ask", json={"text": "vpn down"}).status_code == 503


def test_busy_server_returns_429(monkeypatch, fake_agent):
    slots = threading.BoundedSemaphore(1)
    slots.acquire()
    monkeypatch.setattr(main_module, "_slots", slots)
    assert client.post("/ask", json={"text": "vpn down"}).status_code == 429


def test_api_key_enforced_when_set(monkeypatch, fake_agent):
    monkeypatch.setenv("API_KEY", "secret")
    assert client.post("/ask", json={"text": "vpn down"}).status_code == 401
    ok = client.post("/ask", json={"text": "vpn down"}, headers={"X-API-Key": "secret"})
    assert ok.status_code == 200


def test_ready_reports_missing_model(monkeypatch):
    monkeypatch.setattr(main_module, "_ollama_models", lambda: {"nomic-embed-text:latest"})
    monkeypatch.setattr(main_module, "_index_exists", lambda: True)
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["checks"]["chat_model"] is False