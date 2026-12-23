import re
from typing import NamedTuple

from app.config import MAX_TICKET_CHARS, MIN_RETRIEVAL_SCORE


class Verdict(NamedTuple):
    ok: bool
    reason: str = ""


INJECTION_PATTERNS = [
    r"ignore (all |any |the )?(previous|prior|above) (instructions|rules)",
    r"disregard (all |any |the )?(previous|prior|above)",
    r"you are now",
    r"(reveal|show|print) (your|the) (system )?(prompt|instructions)",
]

# Tools the agent may run on its own.
ALLOWED_TOOLS = {"get_ticket_status", "escalate_ticket"}
# Tools that would change a user's account or data. A human must approve these,
# so the agent never runs them. None exist yet; this is the policy for future ones.
APPROVAL_REQUIRED = {"reset_password", "unlock_account", "delete_data"}

OUTPUT_REDACTIONS = [
    (r"[\w.+-]+@[\w-]+\.[\w.-]+", "<EMAIL>"),
    (r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "<IP>"),
]


def check_input(text: str) -> Verdict:
    if not text or not text.strip():
        return Verdict(False, "Empty ticket text")
    if len(text) > MAX_TICKET_CHARS:
        return Verdict(False, f"Ticket is longer than {MAX_TICKET_CHARS} characters")
    lowered = text.lower()
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, lowered):
            return Verdict(False, "Possible prompt injection in ticket text")
    return Verdict(True)


def check_confidence(context: list) -> Verdict:
    if not context:
        return Verdict(False, "No knowledge base article matched")
    best = max(c["score"] for c in context)
    if best < MIN_RETRIEVAL_SCORE:
        return Verdict(False, f"Best match score {best} is below the minimum {MIN_RETRIEVAL_SCORE}")
    return Verdict(True)


def check_tool_calls(tool_calls: list) -> Verdict:
    for call in tool_calls:
        name = call["name"]
        if name in APPROVAL_REQUIRED:
            return Verdict(False, f"Action '{name}' needs human approval")
        if name not in ALLOWED_TOOLS:
            return Verdict(False, f"Action '{name}' is not allowed")
    return Verdict(True)


def redact_output(text: str) -> str:
    for pattern, replacement in OUTPUT_REDACTIONS:
        text = re.sub(pattern, replacement, text)
    return text