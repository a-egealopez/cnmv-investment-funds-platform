"""Build the hand-written Gold fixture used by the query-layer tests."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import duckdb

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = REPO_ROOT / "tests" / "fixtures" / "gold"
REAL_GOLD = REPO_ROOT / "data" / "exports" / "gold_bi"

TABLES = [
    "dim_compartment",
    "dim_class",
    "mart_fund_class_status",
    "fact_compartment_monthly",
    "meta_run",
    "fact_market_fee_and_aum",
    "mart_fund_panorama",
]


def create_dim_compartment(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        create table dim_compartment (
            compartment_id      BIGINT,
            registration_number BIGINT,
            compartment_number  BIGINT,
            display_name        VARCHAR,
            manager_name        VARCHAR,
            manager_group_name  VARCHAR,
            depositary_name     VARCHAR,
            vocation            VARCHAR
        )
        """
    )
    con.execute(
        """
        insert into dim_compartment values
            (1, 9990, 0, 'EXAMPLE FIXED INCOME, FI', 'NORTE GESTIÓN, SGIIC, S.A.', 'GRUPO FICTICIO', 'BANCO FICTICIO, S.A.', 'Renta Fija Euro'),
            (2, 9991, 0, 'EXAMPLE CLOSED, FI', 'ALFA ASESORES, SGIIC, S.A.', 'ALFA', 'BANCO FICTICIO, S.A.', 'Global'),
            (3, 9992, 1, 'EXAMPLE UMBRELLA, FI · EXAMPLE UMBRELLA/COMPARTMENT B', 'ALFA ASESORES, SGIIC, S.A.', 'ALFA', 'BANCO FICTICIO, S.A.', 'Renta Variable Internacional'),
            (4, 9993, 0, 'EXAMPLE RECENT, FI', 'SUR CAPITAL, SGIIC, S.A.', 'SUR CAPITAL', 'BANCO FICTICIO, S.A.', 'Sin vocación'),
            (5, 9994, 0, 'SELECCIÓN RENTA FIJA, FI', 'NORTE GESTIÓN, SGIIC, S.A.', 'GRUPO FICTICIO', 'BANCO FICTICIO, S.A.', 'Renta Fija Euro')
        """
    )


def create_dim_class(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        create table dim_class (
            class_id       BIGINT,
            compartment_id BIGINT,
            class_number   BIGINT,
            isin           VARCHAR
        )
        """
    )
    con.execute(
        """
        insert into dim_class values
            (-1, NULL, NULL, 'N/D'),
            (101, 1, 1, 'ES0999000010'),
            (102, 1, 2, 'ES0999000020'),
            (103, 1, 3, 'ES0999000020'),
            (200, 2, 0, 'ES0999100000'),
            (201, 2, 1, 'ES0999100010'),
            (300, 3, 0, 'ES0999210000'),
            (401, 4, 1, 'ES0999300010'),
            (402, 4, 2, 'ES0999300020'),
            (501, 5, 1, 'ES0999400010'),
            (502, 5, 2, 'ES0999400020')
        """
    )


def create_mart_fund_class_status(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        create table mart_fund_class_status (
            class_id          BIGINT,
            is_active         BOOLEAN,
            is_representative BOOLEAN,
            is_in_panorama    BOOLEAN
        )
        """
    )
    # Class 200 (9991, class 0) is left out on purpose: the LEFT JOIN must keep it.
    con.execute(
        """
        insert into mart_fund_class_status values
            (101, true, true, true),
            (102, true, false, false),
            (103, false, false, false),
            (201, false, false, false),
            (300, true, true, true),
            (401, false, false, false),
            (402, true, false, false),
            (501, true, false, false),
            (502, true, true, true)
        """
    )


def create_fact_compartment_monthly(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        create table fact_compartment_monthly (
            compartment_id  BIGINT,
            date_key        INTEGER,
            aum             DECIMAL(38,2)
        )
        """
    )
    # 20260731 and 20260930 sit outside the as-of month on purpose: the search
    # must rank by the AUM at meta_run.as_of_date, not by the latest or largest.
    con.execute(
        """
        insert into fact_compartment_monthly values
            (1, 20260731, 300000000.00),
            (1, 20260831, 120000000.00),
            (3, 20260831, 80000000.00),
            (4, 20260831, 80000000.00),
            (4, 20260930, 999000000.00),
            (5, 20260831, 250000000.00)
        """
    )


def create_meta_run(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        create table meta_run (
            as_of_period VARCHAR,
            as_of_date   DATE,
            built_at     TIMESTAMP WITH TIME ZONE
        )
        """
    )
    con.execute(
        """
        insert into meta_run values
            ('202608', DATE '2026-08-31', TIMESTAMPTZ '2026-12-15 16:00:00+01')
        """
    )


def create_fact_market_fee_and_aum(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        create table fact_market_fee_and_aum (
            date_key                INTEGER,
            total_aum_managed       DOUBLE,
            n_manager_groups_active BIGINT
        )
        """
    )
    # 20260930 is after the cut-off on purpose: get_meta must read the
    # as-of month and count only the months up to it.
    con.execute(
        """
        insert into fact_market_fee_and_aum values
            (20260731, 489000000000.0, 81),
            (20260831, 493000000000.0, 80),
            (20260930, 999000000000.0, 99)
        """
    )


def create_mart_fund_panorama(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        create table mart_fund_panorama (
            compartment_id   BIGINT,
            watchlist_status VARCHAR,
            rnk              BIGINT,
            cagr_3y          DOUBLE,
            max_drawdown_3y  DOUBLE,
            sortino_3y       DOUBLE
        )
        """
    )
    # Rank 1 has the lower Sortino on purpose: the watchlist must follow rnk,
    # which compares each fund with its own category, not the raw Sortino.
    con.execute(
        """
        insert into mart_fund_panorama values
            (1, 'not_selected', NULL, 0.01, 0.03, 0.4),
            (3, 'selected', 2, 0.12, 0.08, 3.1),
            (5, 'selected', 1, 0.05, 0.02, 1.9)
        """
    )


def build_fixture(output: Path = DEFAULT_OUTPUT) -> None:
    output = output.resolve()
    if output == REAL_GOLD.resolve():
        raise ValueError("Refusing to overwrite real Gold export")

    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)

    con = duckdb.connect()
    create_dim_compartment(con)
    create_dim_class(con)
    create_mart_fund_class_status(con)
    create_fact_compartment_monthly(con)
    create_meta_run(con)
    create_fact_market_fee_and_aum(con)
    create_mart_fund_panorama(con)
    for table in TABLES:
        path = output / f"{table}.parquet"
        con.execute(f"copy {table} to '{path}' (format parquet)")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build a small deterministic Gold fixture for the query tests."
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    build_fixture(args.output)
    print(f"Gold fixture written to {args.output}")


if __name__ == "__main__":
    main()
