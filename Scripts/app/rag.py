import re
# from app.config import EMBED_MODEL, INDEX_DIR, KB_DIR
from app.config import EMBED_MODEL, INDEX_DIR, KB_DIR, OLLAMA_BASE_URL

from langchain_community.vectorstores import FAISS
from langchain_ollama import OllamaEmbeddings


MAX_CHARS = 700

_embeddings = OllamaEmbeddings(model=EMBED_MODEL, base_url=OLLAMA_BASE_URL)
_db = None


def load_articles():
    """Read every Markdown article in the knowledge base."""
    return [(p.name, p.read_text(encoding="utf-8")) for p in sorted(KB_DIR.glob("*.md"))]


def _split_long(text, limit):
    """Split a long section on line breaks so no piece exceeds the limit."""
    pieces, current = [], ""
    for line in text.splitlines():
        if current and len(current) + len(line) + 1 > limit:
            pieces.append(current.strip())
            current = ""
        current += line + "\n"
    if current.strip():
        pieces.append(current.strip())
    return pieces


def chunk_article(filename, text):
    """Split one article into section-level chunks that carry their own context."""
    title_match = re.search(r"^# (.+)$", text, re.MULTILINE)
    title = title_match.group(1).strip() if title_match else filename
    cat_match = re.search(r"## Category\s+(.+)", text)
    category = cat_match.group(1).strip() if cat_match else "Unknown"

    chunks = []
    for part in re.split(r"^## ", text, flags=re.MULTILINE)[1:]:
        section, _, body = part.partition("\n")
        section, body = section.strip(), body.strip()
        if section == "Category" or not body:
            continue
        for piece in _split_long(body, MAX_CHARS):
            chunks.append({
                "text": f"{title} | {category} | {section}\n{piece}",
                "source": filename,
                "title": title,
                "category": category,
                "section": section,
            })
    return chunks


def build_index():
    """Chunk, embed, and save the FAISS index. Run this after any article change."""
    articles = load_articles()
    chunks = []
    for filename, text in articles:
        chunks.extend(chunk_article(filename, text))
    if not chunks:
        raise RuntimeError("No chunks found. Check that data/kb/ has .md files.")

    vectors = _embeddings.embed_documents(["search_document: " + c["text"] for c in chunks])
    db = FAISS.from_embeddings(
        text_embeddings=[(c["text"], v) for c, v in zip(chunks, vectors)],
        embedding=_embeddings,
        metadatas=[{k: c[k] for k in ("source", "title", "category", "section")} for c in chunks],
        normalize_L2=True,
    )
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    db.save_local(str(INDEX_DIR))
    print(f"Indexed {len(chunks)} chunks from {len(articles)} articles")


def _get_db():
    global _db
    if _db is None:
        _db = FAISS.load_local(
            str(INDEX_DIR), _embeddings,
            allow_dangerous_deserialization=True,  # safe: we created this file ourselves
            normalize_L2=True,
        )
    return _db


def search(query, k=3):
    """Return the top k chunks with a cosine-style similarity score (higher is better)."""
    vec = _embeddings.embed_query("search_query: " + query)
    results = _get_db().similarity_search_with_score_by_vector(vec, k=k)
    return [
        {
            "text": doc.page_content,
            "source": doc.metadata["source"],
            "section": doc.metadata["section"],
            "score": round(1 - float(dist) / 2, 4),
        }
        for doc, dist in results
    ]


def search_articles(query, k=3):
    """Return the best chunk from each of the top k distinct articles."""
    best = {}
    for hit in search(query, k=10):
        best.setdefault(hit["source"], hit)
    return list(best.values())[:k]

def ensure_index():
    """Build the index on first start if it does not exist yet."""
    if not (INDEX_DIR / "index.faiss").exists():
        build_index()


def warm_up():
    """Load the index into memory so the first request is not slow."""
    _get_db()

if __name__ == "__main__":
    build_index()