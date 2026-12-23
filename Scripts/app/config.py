import os
from pathlib import Path

DATA_DIR = Path("data")
KB_DIR = DATA_DIR / "kb"
INDEX_DIR = DATA_DIR / "index"
MOCK_STATUS_FILE = DATA_DIR / "mock" / "ticket_status.json"
ESCALATION_LOG = DATA_DIR / "runtime" / "escalations.jsonl"

# CHAT_MODEL = "qwen3:8b"   # change to qwen3:4b if your machine is smaller
CHAT_MODEL = os.getenv("CHAT_MODEL", "qwen3:4b")
EMBED_MODEL = "nomic-embed-text"
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
MAX_CONCURRENT_REQUESTS = int(os.getenv("MAX_CONCURRENT_REQUESTS", "2"))    
MAX_AGENT_STEPS = 6


MIN_RETRIEVAL_SCORE = 0.50   # placeholder: Step 4 calibrates this from your data
MAX_TICKET_CHARS = 2000
LLM_TIMEOUT_SECONDS = 120