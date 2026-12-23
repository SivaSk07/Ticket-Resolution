from langchain_ollama import ChatOllama

from app.config import CHAT_MODEL, LLM_TIMEOUT_SECONDS, OLLAMA_BASE_URL


def get_llm():
    """Chat model with repeatable output, no thinking mode, and a hard timeout."""
    return ChatOllama(
        model=CHAT_MODEL,
        base_url=OLLAMA_BASE_URL,
        temperature=0,
        reasoning=False,
        client_kwargs={"timeout": LLM_TIMEOUT_SECONDS},
    )