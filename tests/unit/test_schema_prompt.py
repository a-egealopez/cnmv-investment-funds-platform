import duckdb
import pytest

from assistant import build_schema_prompt as bsp
from assistant.config import ALLOWED_TABLES


@pytest.fixture
def con():
    with duckdb.connect() as connection:
        connection.execute(
            "CREATE TABLE funds AS SELECT 'Fund ' || i AS name, "
            "'Global' AS vocation, 'x' AS fund_key FROM range(20) AS t(i)"
        )
        yield connection


def model(*columns):
    return {
        "name": "funds",
        "description": "One row\nper fund.",
        "columns": {column: {"description": f"The {column}."} for column in columns},
    }


def test_describe_table_lists_few_values_and_skips_hidden_columns(con):
    assert bsp.describe_table(con, model("name", "vocation", "fund_key")) == (
        "### funds\n"
        "One row per fund.\n"
        "- name (VARCHAR): The name.\n"
        "- vocation (VARCHAR): The vocation. Values: 'Global'."
    )


def test_describe_table_fails_on_undocumented_column(con):
    with pytest.raises(KeyError, match="vocation"):
        bsp.describe_table(con, model("name"))


def test_committed_prompt_is_up_to_date():
    prompt = bsp.SCHEMA_PROMPT.read_text(encoding="utf-8")
    tables = {line[4:] for line in prompt.splitlines() if line.startswith("### ")}
    assert tables == ALLOWED_TABLES
    for example in bsp.load_examples(bsp.EXAMPLES):
        assert example["question"] in prompt
        assert example["sql"].strip() in prompt
