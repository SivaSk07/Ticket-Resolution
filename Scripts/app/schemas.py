from typing import Literal

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    ticket_id: str | None = Field(
        default=None,
        pattern=r"^T\d{3,6}$",
        description="Ticket ID such as T123. Generated if you leave it out.",
    )
    text: str = Field(
        min_length=1,
        max_length=10000,
        description="The user's support request in their own words.",
    )

    model_config = {
        "json_schema_extra": {"examples": [{"text": "hi i cant log in, think my password expired"}]}
    }


class AskResponse(BaseModel):
    ticket_id: str
    decision: Literal["resolved", "escalated"]
    answer: str
    category: str
    source_article: str | None
    steps: int