"""Ask the model for the SQL that answer a question."""

from __future__ import annotations

from anthropic import Anthropic, transform_schema
from anthropic.types import Message, MessageParam
from pydantic import BaseModel, Field

from assistant.config import MODEL

# The reasoning of the model counts towards this limit.
MAX_TOKENS = 4000


class SQLAnswer(BaseModel):
    """What the model returns for a question."""

    can_answer: bool = Field(description="False if the tables cannot answer it.")
    sql: str | None = Field(description="One DuckDB SELECT, or null if not answered.")
    assumptions: list[str] = Field(
        description="Choices made where the question is ambiguous, or empty."
    )
    reason: str = Field(description="One sentence on how it is answered, or why not.")


def generate_sql(
    client: Anthropic, system: str, messages: list[MessageParam]
) -> tuple[SQLAnswer | None, Message]:
    """The answer, or None if the model refused or was cut off, and the response."""
    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=[
            {"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}
        ],
        messages=messages,
        output_config={
            "effort": "low",
            "format": {"type": "json_schema", "schema": transform_schema(SQLAnswer)},
        },
    )
    if response.stop_reason != "end_turn":
        return None, response
    text = next(block.text for block in response.content if block.type == "text")
    return SQLAnswer.model_validate_json(text), response
