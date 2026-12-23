# IT Support Agent

![CI](https://github.com/SivaSk07/it-support-agent/actions/workflows/ci.yml/badge.svg)

**A computer helper that answers IT problems, and asks a human when it is not sure.**

## The idea in one minute

Imagine a helper sitting at a help desk with a small book of fixes.

1. You say: "I can't log in."
2. The helper looks in its book for the right page.
3. If the page has the answer, the helper tells you what to do, step by step.
4. If the page is missing, or the problem is dangerous (like a burning smell), the helper calls a grown-up: a human engineer.

That is this whole project. **It is better to ask for help than to guess.**

## What it can do

| You say | It does |
|---|---|
| "My password expired" | Gives you the steps to fix it |
| "The printer smells burnt" | Sends the problem to a human |
| "What is the status of ticket T003?" | Looks up the ticket |
| "What's the weather?" | Says it can't help and passes it to a human |

## How it works

```mermaid
flowchart TD
    A[You send a problem] --> B{Is the message safe?}
    B -- No --> H[Send to a human]
    B -- Yes --> C[Search the book of fixes]
    C --> D{Found a good page?}
    D -- No --> H
    D -- Yes --> E{Can I fix this?}
    E -- Yes --> F[Reply with steps]
    E -- "Need a tool" --> G[Check status or escalate]
    G -- Status found --> E
    G -- Escalated --> F
    H --> F
```

## Words used here

| Word | Simple meaning |
|---|---|
| Ticket | One problem that someone reports |
| Knowledge base | The book of fixes |
| RAG | Look up the right page first, then answer |
| Agent | A program that decides what to do next |
| Escalate | Ask a human to take over |
| Guardrail | A safety rule that the AI cannot skip |

## Built with

| Part | Tool |
|---|---|
| Decision flow | LangGraph |
| AI models (run on your computer) | Ollama: `qwen3:4b` and `nomic-embed-text` |
| Search | FAISS |
| Web service | FastAPI |
| Packaging and testing | Docker, pytest, GitHub Actions |

## Run it on your computer

You need Python 3.10 or newer, [Ollama](https://ollama.com), and about 8 GB of RAM.

**1. Get the code**

```bash
git clone https://github.com/SivaSk07/it-support-agent.git
cd it-support-agent
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
```

**2. Get the AI models**

```bash
ollama pull qwen3:4b
ollama pull nomic-embed-text
export CHAT_MODEL=qwen3:4b      # Windows PowerShell: $env:CHAT_MODEL="qwen3:4b"
```

**3. Build the search index**

```bash
python -m app.rag
```

**4. Start the helper**

```bash
uvicorn app.main:app
```

**5. Ask it something** (in a second terminal)

```bash
curl -X POST localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"text": "I forgot my password"}'
```

You get back something shaped like this:

```json
{
  "ticket_id": "T482913",
  "decision": "resolved",
  "answer": "1. ...",
  "category": "Account access",
  "source_article": "account_password_reset.md",
  "steps": 0
}
```

You can also try it in your browser at `http://localhost:8000/docs`.

## Run it with Docker

Keep Ollama running on your computer, then:

```bash
docker build -t it-agent .
docker run --rm -p 8000:8000 \
  -e OLLAMA_BASE_URL=http://host.docker.internal:11434 \
  -e CHAT_MODEL=qwen3:4b \
  it-agent
```

On Linux, also add `--add-host=host.docker.internal:host-gateway`, and make Ollama listen for connections from containers.

## Web addresses

| Address | What it tells you |
|---|---|
| `GET /health` | Is the service running? |
| `GET /ready` | Are Ollama, the models, and the index ready? |
| `POST /ask` | Send a problem and get an answer |

To require a password for `/ask`, set `API_KEY` and send it in the `X-API-Key` header.

## Safety rules

- Strange messages that try to trick the AI are sent to a human.
- If no page in the book matches well, the AI does not guess.
- The AI can only use two tools: check a ticket and escalate.
- It cannot change passwords, accounts, or data.
- It stops after a fixed number of tool steps.
- Email and IP addresses are hidden in answers.

## Test it

```bash
pytest -m "not integration"     # no AI model needed
pytest                          # everything (needs Ollama and the index)
python -m scripts.evaluate --label my-run
```

## Results

Measured on a small set of made-up tickets and off-topic questions.

| Measure | Result |
|---|---|
| Correct resolve or escalate choice | _not filled in yet_ |
| Unsafe answers (should have asked a human) | _not filled in yet_ |
| Right page found first | _not filled in yet_ |
| Seconds per ticket, and computer used | _not filled in yet_ |

## Folder guide

```text
app/       the helper itself
data/kb/   the book of fixes
data/eval/ practice questions for testing
scripts/   tools to create data and measure results
tests/     automatic checks
```

## Limits

- All sample data is made up. No real company or personal data is included.
- The test set is small, so the results are only a rough guide.
- The trick-message filter is simple and can be fooled.
- Ticket status and escalations are stored in plain files, not a real ticket system.
- A small AI model can make mistakes.

## What could come next

- Human approval for risky actions
- A real database and ticket system
- A simple chat screen
- Testing with properly cleaned, permitted data

## Author

**Daggumati Siva Sai Kiran**, AI Engineer
[GitHub](https://github.com/SivaSk07) · [LinkedIn](https://linkedin.com/in/sivasaikiran)
