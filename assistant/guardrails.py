"""Check the SQL written by the model before running it."""

from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

from assistant.config import ALLOWED_TABLES

MAX_ROWS = 200

# Names as sqlglot gives them: strftime is time_to_str and
# quantile_cont is percentile_cont.
ALLOWED_FUNCTIONS = frozenset(
    {
        # Conditions and types
        "and",
        "or",
        "case",
        "if",
        "exists",
        "coalesce",
        "nullif",
        "cast",
        "try_cast",
        # Aggregates
        "count",
        "count_if",
        "sum",
        "avg",
        "min",
        "max",
        "arg_min",
        "arg_max",
        "median",
        "percentile_cont",
        "stddev",
        "stddev_samp",
        "variance",
        "corr",
        # Windows
        "row_number",
        "rank",
        "dense_rank",
        "percent_rank",
        "ntile",
        "lag",
        "lead",
        "first_value",
        "last_value",
        # Numbers
        "abs",
        "round",
        "floor",
        "ceil",
        "ln",
        "exp",
        "sqrt",
        "power",
        "least",
        "greatest",
        # Text
        "lower",
        "upper",
        "trim",
        "length",
        "concat",
        "contains",
        "starts_with",
        "strip_accents",
        # Dates
        "extract",
        "year",
        "quarter",
        "month",
        "date_trunc",
        "timestamp_trunc",
        "date_add",
        "datediff",
        "time_to_str",
        "str_to_time",
    }
)


class UnsafeSQL(ValueError):
    """The query is not a single SELECT over the allowed tables."""


def parse_select(sql: str) -> exp.Query:
    "The parsed query, if it is a single SELECT."
    try:
        statements = sqlglot.parse(sql, read="duckdb")
    except SqlglotError as error:
        raise UnsafeSQL(f"Invalid SQL: {error}") from error
    if len(statements) != 1 or not isinstance(statements[0], exp.Query):
        raise UnsafeSQL("Only a single SELECT is allowed")
    return statements[0]


def check_tables(tree: exp.Query) -> None:
    "Every table must be allowed or defined by the query itself."
    ctes = list(tree.find_all(exp.CTE))
    if not all(isinstance(cte.this, exp.Query) for cte in ctes):
        raise UnsafeSQL("Only SELECT is allowed inside WITH")
    known = ALLOWED_TABLES | {cte.alias.lower() for cte in ctes}
    for table in tree.find_all(exp.Table):
        if table.db or table.name.lower() not in known:
            raise UnsafeSQL(f"Table not allowed: {table.sql(dialect='duckdb')}")


def check_functions(tree: exp.Query) -> None:
    """Every function must be in the allowed list."""
    for function in tree.find_all(exp.Func):
        unknown = isinstance(function, exp.Anonymous)
        name = function.name if unknown else function.sql_name()
        if name.lower() not in ALLOWED_FUNCTIONS:
            raise UnsafeSQL(f"Function not allowed: {name.lower()}")


def cap_rows(tree: exp.Query) -> exp.Query:
    """The query with a limit of MAX_ROWS, unless it already has a lower one."""
    limit = tree.args.get("limit")
    if (
        isinstance(limit, exp.Limit)
        and limit.expression.is_int
        and not limit.args.get("limit_options")  # LIMIT 10%
        and int(limit.expression.name) <= MAX_ROWS
    ):
        return tree
    return tree.limit(MAX_ROWS)


def validate(sql: str) -> str:
    """The query ready to run, or UnsafeSQL."""
    tree = parse_select(sql)
    check_tables(tree)
    check_functions(tree)
    return cap_rows(tree).sql(dialect="duckdb")
