import hmac
import logging
import os
import secrets
import threading
import time
import uuid
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse

from app.agent import run_ticket
from app.config import CHAT_MODEL, EMBED_MODEL, INDEX_DIR, MAX_CONCURRENT_REQUESTS, OLLAMA_BASE_URL
from app.logging_config import setup_logging
from app.rag import ensure_index, warm_up
from app.schemas import AskRequest, AskResponse

logger = logging.getLogger("api")
_slots = threading.BoundedSemaphore(MAX_CONCURRENT_REQUESTS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    try:
        ensure_index()
        warm_up()
    except Exception:
        logger.exception("Could not prepare the search index; /ready will report not ready")
    yield


app = FastAPI(title="IT Support Agent", lifespan=lifespan)


# ---------- Request logging ----------

@app.middleware("http")
async def log_requests(request: Request, call_next):
    request_id = uuid.uuid4().hex[:8]
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("request_id=%s unhandled error on %s", request_id, request.url.path)
        return JSONResponse(
            {"detail": "Internal server error"}, status_code=500,
            headers={"X-Request-ID": request_id},
        )
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "request_id=%s method=%s path=%s status=%s ms=%.0f",
        request_id, request.method, request.url.path, response.status_code,
        (time.perf_counter() - start) * 1000,
    )
    return response


# ---------- Optional API key ----------

def require_api_key(x_api_key: str | None = Header(default=None)):
    expected = os.getenv("API_KEY", "")
    if expected and not hmac.compare_digest((x_api_key or "").encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


# ---------- Health and readiness ----------

@app.get("/health")
def health():
    """Liveness: the process is running."""
    return {"status": "ok"}


def _ollama_models():
    resp = httpx.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=3)
    resp.raise_for_status()
    return {m["name"] for m in resp.json().get("models", [])}


def _index_exists():
    return (INDEX_DIR / "index.faiss").exists()


def _has(models, wanted):
    return wanted in models or f"{wanted}:latest" in models


@app.get("/ready")
def ready():
    """Readiness: everything the agent needs is reachable."""
    checks = {"ollama": False, "chat_model": False, "embed_model": False, "index": _index_exists()}
    try:
        models = _ollama_models()
        checks.update(
            ollama=True,
            chat_model=_has(models, CHAT_MODEL),
            embed_model=_has(models, EMBED_MODEL),
        )
    except Exception:
        pass
    ok = all(checks.values())
    return JSONResponse({"ready": ok, "checks": checks}, status_code=200 if ok else 503)


# ---------- The agent endpoint ----------

def _new_ticket_id():
    return f"T{secrets.randbelow(900000) + 100000}"


@app.post("/ask", response_model=AskResponse, dependencies=[Depends(require_api_key)])
def ask(body: AskRequest):
    if not _slots.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="Server is busy. Try again shortly.")
    try:
        ticket_id = body.ticket_id or _new_ticket_id()
        result = run_ticket(ticket_id, body.text)
    finally:
        _slots.release()

    logger.info(
        "ticket_id=%s decision=%s category=%s steps=%s block=%r chars=%s",
        ticket_id, result["decision"], result["category"], result["steps"],
        result["block_reason"], len(body.text),
    )
    if result["decision"] == "failed":
        logger.error("ticket_id=%s could not be processed or escalated: %s", ticket_id, result["error"])
        raise HTTPException(status_code=503, detail="Could not process or escalate the ticket.")

    return AskResponse(
        ticket_id=ticket_id,
        decision=result["decision"],
        answer=result["answer"],
        category=result["category"],
        source_article=result["top_article"],
        steps=result["steps"],
    )