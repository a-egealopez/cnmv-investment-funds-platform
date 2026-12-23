import duckdb
import pytest

from tests.fixtures.build_gold_fixture import REAL_GOLD, TABLES, build_fixture

pytestmark = pytest.mark.skipif(
    not (REAL_GOLD / "_manifest.json").exists(),
    reason="Gold export not available (run the pipeline locally to check the fixture)",
)


@pytest.fixture(scope="module")
def fixture_dir(tmp_path_factory):
    output = tmp_path_factory.mktemp("gold")
    build_fixture(output)
    return output


def _schema(path):
    with duckdb.connect() as con:
        rows = con.execute(f"describe select * from read_parquet('{path}')").fetchall()
    return {name: column_type for name, column_type, *_ in rows}


@pytest.mark.parametrize("table", TABLES)
def test_fixture_columns_match_gold_export(fixture_dir, table):
    real_path = REAL_GOLD / f"{table}.parquet"
    assert real_path.exists(), f"{table} is not in the Gold export"

    fixture_schema = _schema(fixture_dir / f"{table}.parquet")
    real_schema = _schema(real_path)

    missing = sorted(set(fixture_schema) - set(real_schema))
    assert not missing, f"{table}: columns not in the Gold export: {missing}"

    mismatched = {
        name: (column_type, real_schema[name])
        for name, column_type in fixture_schema.items()
        if column_type != real_schema[name]
    }
    assert not mismatched, f"{table}: (fixture type, Gold type): {mismatched}"
