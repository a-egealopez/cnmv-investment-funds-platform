import pytest
import yaml

from assistant.build_schema_prompt import EXAMPLES
from assistant.guardrails import UnsafeSQL, validate

PROMPT_EXAMPLES = yaml.safe_load(EXAMPLES.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "SELECT (",
        "SELECT 'unclosed",
        "DROP TABLE dim_class",
        "COPY dim_class TO 'out.csv'",
        "ATTACH 'other.db'",
        "SELECT 1; DELETE FROM dim_class",
        "WITH gone AS (DELETE FROM dim_class RETURNING *) SELECT * FROM gone",
    ],
)
def test_rejects_anything_but_one_select(sql):
    with pytest.raises(UnsafeSQL):
        validate(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM fact_unknown",
        "SELECT * FROM information_schema.tables",
        "SELECT * FROM other.dim_class",
        "SELECT * FROM '/etc/passwd'",
        "SELECT * FROM read_csv('/etc/passwd')",
        "SELECT * FROM duckdb_settings()",
        "SELECT * FROM dim_class WHERE class_id IN (SELECT name FROM secrets)",
    ],
)
def test_rejects_other_tables(sql):
    with pytest.raises(UnsafeSQL, match="Table not allowed"):
        validate(sql)


def test_accepts_tables_defined_by_the_query():
    validate("WITH top AS (SELECT * FROM Dim_Class) SELECT * FROM top")


@pytest.mark.parametrize("example", PROMPT_EXAMPLES)
def test_accepts_the_prompt_examples(example):
    validate(example["sql"])


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT getenv('HOME')",
        "SELECT current_setting('home_directory')",
        "SELECT repeat('a', 1000000000)",
        "SELECT name FROM dim_class WHERE inception_date < current_date",
    ],
)
def test_rejects_other_functions(sql):
    with pytest.raises(UnsafeSQL, match="Function not allowed"):
        validate(sql)


@pytest.mark.parametrize(
    "expression",
    [
        "CASE WHEN a > 0 AND b > 0 OR c THEN 1 END",
        "quantile_cont(a, 0.5)",
        "strftime(a, '%Y')",
        "date_trunc('year', a)",
        "date_diff('day', a, b)",
        "lag(a) OVER (ORDER BY b)",
        "max_by(a, b)",
    ],
)
def test_accepts_common_functions(expression):
    validate(f"SELECT {expression} FROM dim_class")


@pytest.mark.parametrize(
    ("limit", "expected"),
    [
        ("", "LIMIT 200"),
        ("LIMIT 5", "LIMIT 5"),
        ("LIMIT 1000", "LIMIT 200"),
        ("LIMIT 100 + 900", "LIMIT 200"),
        ("LIMIT 50%", "LIMIT 200"),
        ("FETCH FIRST 1000 ROWS ONLY", "LIMIT 200"),
    ],
)
def test_caps_the_rows(limit, expected):
    sql = validate(f"SELECT name FROM dim_class {limit}")
    assert sql.endswith(f"dim_class {expected}")
