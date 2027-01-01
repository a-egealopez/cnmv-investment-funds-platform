"""Describe the Gold tables for the model, from the dbt docs and the exported data."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import yaml

from api import queries
from assistant.config import ALLOWED_TABLES, HIDDEN_COLUMNS
from config import EXPORTS_DIR, PROJECT_ROOT

MANIFEST = PROJECT_ROOT / "dbt" / "target" / "manifest.json"
GOLD_EXPORT_DIR = EXPORTS_DIR / "gold_bi"
EXAMPLES = Path(__file__).with_name("prompt_examples.yaml")
SCHEMA_PROMPT = Path(__file__).with_name("schema_prompt.md")
# Text columns with few values list them, so the model filters by the exact text.
MAX_LISTED_VALUES = 15
# Longer values are sentences, not codes to filter by.
MAX_VALUE_LENGTH = 40
RULES = """\
You turn questions about Spanish investment funds into one DuckDB SQL query.

## Rules
- Use only the tables and columns described below. Never invent a name.
- If they cannot answer the question, say so instead of guessing.
- If the question is ambiguous, choose one meaning and state it as an assumption.
- The data ends on {as_of}. "Today", "now" and "this year" refer to that date.
- A fund is a compartment: join on compartment_id and show its display_name.
- To compare or rank funds as of {as_of}, start from mart_fund_panorama.
- mart_fund_panorama leaves out many funds. For totals (by manager, category or the
  whole market) use the last month of fact_compartment_monthly.
- Amounts are in euros. Returns, fees and weights are fractions: 0.05 is 5%.
- Drawdowns are positive: 0.20 is a 20% fall. In peer_percentile, 1 is the best.
- Fees add up during the year, so June covers six months. For yearly fees use the
  *_annualized_rate columns of fact_fund_period_financials.
- A manager ("gestora") is manager_name in dim_compartment. Use manager_group_name
  and its tables only when the question asks for groups.
- Write the assumptions and the reason in the language of the question.
- A category is vocation in dim_compartment, and its family is vocation_family there.
- "Best funds" without a category means the watchlist, ordered by rnk. State as an
  assumption that it compares the 3-year Sortino of each fund with its category,
  with at most two funds per category.
- "Best funds" of a category means its top 10 by sortino_3y, not the watchlist.
- Rankings describe past results. Never call them official or a recommendation.
"""


def load_models(manifest: Path) -> dict[str, dict]:
    """dbt models by name."""
    nodes = json.loads(manifest.read_text(encoding="utf-8"))["nodes"].values()
    return {node["name"]: node for node in nodes if node["resource_type"] == "model"}


def list_values(relation: duckdb.DuckDBPyRelation, column: str) -> str:
    """The values of a column, or an empty string if they are too many or too long."""
    distinct = relation.filter(f"{column} IS NOT NULL").select(column).distinct()
    rows = distinct.order(column).limit(MAX_LISTED_VALUES + 1).fetchall()
    too_long = any(len(value) > MAX_VALUE_LENGTH for (value,) in rows)
    if len(rows) > MAX_LISTED_VALUES or too_long:
        return ""
    return " Values: " + ", ".join(f"'{value}'" for (value,) in rows) + "."


def describe_table(con: duckdb.DuckDBPyConnection, model: dict) -> str:
    """One table: its description and one line per exported column."""
    table = model["name"]
    lines = [f"### {table}", " ".join(model["description"].split())]
    relation = con.table(table)
    for column, dtype in zip(relation.columns, relation.types, strict=True):
        if column in HIDDEN_COLUMNS:
            continue
        description = " ".join(model["columns"][column]["description"].split())
        values = list_values(relation, column) if str(dtype) == "VARCHAR" else ""
        lines.append(f"- {column} ({dtype}): {description}{values}")
    return "\n".join(lines)


def load_examples(path: Path) -> list[dict[str, str]]:
    """Questions with the SQL that answers them."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def build(
    con: duckdb.DuckDBPyConnection,
    models: dict[str, dict],
    examples: list[dict[str, str]],
) -> str:
    """The whole prompt: rules, allowed tables and examples."""
    # Its own cursor: DuckDB allows one unfinished result per connection
    as_of = queries.get_meta(con.cursor())["as_of_date"]
    tables = [describe_table(con, models[name]) for name in sorted(ALLOWED_TABLES)]
    solved = [f"Question: {e['question']}\nSQL:\n{e['sql'].strip()}" for e in examples]
    sections = [RULES.format(as_of=as_of).strip(), "## Tables", *tables]
    return "\n\n".join([*sections, "## Examples", *solved]) + "\n"


if __name__ == "__main__":
    prompt = build(
        queries.connect(GOLD_EXPORT_DIR), load_models(MANIFEST), load_examples(EXAMPLES)
    )
    SCHEMA_PROMPT.write_text(prompt, encoding="utf-8")
    print(f"{SCHEMA_PROMPT.name}: {len(prompt)} characters")
