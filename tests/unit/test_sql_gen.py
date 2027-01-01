from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from assistant.sql_gen import generate_sql

ANSWER = (
    '{"can_answer": true, "sql": "SELECT 1", '
    '"assumptions": ["Best means highest Sortino"], "reason": "Ranks the funds."}'
)


def fake_client(text, stop_reason):
    """A client that always returns the same response."""
    content = [SimpleNamespace(type="thinking")]
    if text:
        content.append(SimpleNamespace(type="text", text=text))
    response = SimpleNamespace(content=content, stop_reason=stop_reason)
    client = Mock()
    client.messages.create.return_value = response
    return client


def test_reads_the_answer():
    answer, _ = generate_sql(fake_client(ANSWER, "end_turn"), "schema", [])
    assert answer is not None
    assert answer.sql == "SELECT 1"
    assert answer.assumptions == ["Best means highest Sortino"]


@pytest.mark.parametrize(
    ("text", "stop_reason"),
    [("", "refusal"), (ANSWER[:30], "max_tokens"), (ANSWER, "refusal")],
)
def test_does_not_read_refused_or_cut_off_answers(text, stop_reason):
    answer, response = generate_sql(fake_client(text, stop_reason), "schema", [])
    assert answer is None
    assert response.stop_reason == stop_reason
