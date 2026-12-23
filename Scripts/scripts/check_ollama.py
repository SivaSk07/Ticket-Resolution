from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_core.tools import tool

CHAT_MODEL = "qwen3:8b"          # change to qwen3:4b if needed
EMBED_MODEL = "nomic-embed-text"

# 1. Embeddings
emb = OllamaEmbeddings(model=EMBED_MODEL)
vec = emb.embed_query("vpn keeps disconnecting")
print("1. Embedding length:", len(vec))   # expect 768

# 2. Plain chat
llm = ChatOllama(model=CHAT_MODEL, temperature=0)
reply = llm.invoke("Reply with exactly one word: ready")
print("2. Chat reply:", reply.content)

# 3. Tool calling
@tool
def get_ticket_status(ticket_id: str) -> str:
    """Look up the status of a support ticket by its ID."""
    return "open"

llm_tools = llm.bind_tools([get_ticket_status])
result = llm_tools.invoke("What is the status of ticket T001?")
print("3. Tool calls:", result.tool_calls)