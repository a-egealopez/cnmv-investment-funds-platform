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
    "meta_test_results",
    "fact_market_fee_and_aum",
    "mart_fund_panorama",
    "fact_fund_quarterly_metrics",
    "dim_date",
    "fact_class_nav_weekly",
    "fact_estr_weekly",
    "fact_nav_daily",
    "meta_source_files",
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
            (6, 9995, 0, 'UNRANKED, FI', 'SUR CAPITAL, SGIIC, S.A.', 'SUR CAPITAL', 'BANCO FICTICIO, S.A.', 'Sin vocación'),
            (5, 9994, 0, 'SELECCIÓN RENTA FIJA, FI', 'NORTE GESTIÓN, SGIIC, S.A.', 'GRUPO FICTICIO', 'BANCO FICTICIO, S.A.', 'Renta Fija Euro')
        """
    )


def create_dim_class(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        create table dim_class (
            class_id            BIGINT,
            compartment_id      BIGINT,
            class_number        BIGINT,
            class_name          VARCHAR,
            isin                VARCHAR,
            class_currency_code VARCHAR
        )
        """
    )
    con.execute(
        """
        insert into dim_class values
            (-1, NULL, NULL, NULL, 'N/D', NULL),
            (101, 1, 1, 'CLASE A', 'ES0999000010', 'EUR'),
            (102, 1, 2, 'CLASE I', 'ES0999000020', 'USD'),
            (103, 1, 3, 'CLASE R', 'ES0999000020', 'EUR'),
            (200, 2, 0, 'CLASE 0', 'ES0999100000', 'EUR'),
            (201, 2, 1, 'CLASE A', 'ES0999100010', 'EUR'),
            (300, 3, 0, 'CLASE 0', 'ES0999210000', 'EUR'),
            (401, 4, 1, 'CLASE A', 'ES0999300010', 'EUR'),
            (402, 4, 2, 'CLASE B', 'ES0999300020', 'EUR'),
            (501, 5, 1, 'CLASE A', 'ES0999400010', 'EUR'),
            (502, 5, 2, 'CLASE B', 'ES0999400020', 'EUR'),
            (600, 6, 0, 'CLASE 0', 'ES0999500000', 'EUR')
        """
    )


def create_mart_fund_class_status(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        create table mart_fund_class_status (
            class_id          BIGINT,
            is_active         BOOLEAN,
            is_representative BOOLEAN,
            is_in_panorama    BOOLEAN,
            status            VARCHAR,
            status_reason     VARCHAR
        )
        """
    )
    # Class 200 (9991, class 0) is left out on purpose: the LEFT JOIN must keep it.
    con.execute(
        """
        insert into mart_fund_class_status values
            (101, true, true, true, 'in_panorama', NULL),
            (102, true, false, false, 'other_currency', 'Class currency is not EUR'),
            (103, false, false, false, 'no_recent_nav', 'No recent NAV'),
            (201, false, false, false, 'no_recent_nav', 'No recent NAV'),
            (300, true, true, true, 'in_panorama', NULL),
            (401, false, false, false, 'no_recent_nav', 'No recent NAV'),
            (402, true, false, false, 'short_history', 'Short history'),
            (501, true, false, false, 'not_representative', 'Another class'),
            (502, true, true, true, 'in_panorama', NULL),
            (600, true, true, true, 'in_panorama', NULL)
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


def create_meta_test_results(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        create table meta_test_results (
            built_at     TIMESTAMP WITH TIME ZONE,
            tests_total  INTEGER,
            tests_passed INTEGER,
            tests_warned INTEGER
        )
        """
    )
    # Same built_at as meta_run: both belong to the same build.
    con.execute(
        """
        insert into meta_test_results values
            (TIMESTAMPTZ '2026-12-15 16:00:00+01', 297, 296, 1)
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
            compartment_id    BIGINT,
            class_id          BIGINT,
            watchlist_status  VARCHAR,
            rnk               BIGINT,
            ret_1y            DOUBLE,
            vol_1y            DOUBLE,
            max_drawdown_1y   DOUBLE,
            cagr_3y           DOUBLE,
            vol_3y            DOUBLE,
            max_drawdown_3y   DOUBLE,
            sortino_3y        DOUBLE,
            cagr_5y           DOUBLE,
            vol_5y            DOUBLE,
            max_drawdown_5y   DOUBLE,
            sortino_5y        DOUBLE,
            srri_like_class   INTEGER,
            sortino_status_3y VARCHAR,
            aum               DOUBLE,
            participants      BIGINT,
            n_peers           BIGINT,
            peer_percentile   DOUBLE,
            peer_quartile     INTEGER,
            star_rating       INTEGER
        )
        """
    )
    # Rank 1 has the lower Sortino on purpose: the watchlist must follow rnk,
    # which compares each fund with its own category, not the raw Sortino.
    # Compartment 6 is compared but not ranked, and has no 5-year metrics.
    con.execute(
        """
        insert into mart_fund_panorama values
            (1, 101, 'not_selected', NULL,
             0.02, 0.02, 0.01, 0.01, 0.03, 0.03, 0.4, 0.01, 0.04, 0.07, 0.2,
             3, 'ok', 120000000, 900, 2, 100, 4, 1),
            (3, 300, 'selected', 2,
             0.15, 0.10, 0.05, 0.12, 0.11, 0.08, 3.1, 0.10, 0.12, 0.20, 1.5,
             5, 'ok', 80000000, 400, 1, 1, 1, 5),
            (5, 502, 'selected', 1,
             0.03, 0.01, 0.005, 0.05, 0.02, 0.02, 1.9, 0.04, 0.03, 0.06, 1.2,
             3, 'ok', 250000000, 8400, 2, 1, 1, 5),
            (6, 600, 'not_selected', NULL,
             0.02, 0.01, 0.005, 0.03, 0.01, 0.01, 0.9, NULL, NULL, NULL, NULL,
             2, 'ok', 50000000, 200, NULL, NULL, NULL, NULL)
        """
    )


def create_fact_fund_quarterly_metrics(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        create table fact_fund_quarterly_metrics (
            class_id                 BIGINT,
            date_key                 INTEGER,
            total_expense_ratio_rate DOUBLE
        )
        """
    )
    # 20260930 is after the cut-off on purpose. Class 102 has no row.
    con.execute(
        """
        insert into fact_fund_quarterly_metrics values
            (101, 20260331, 0.0040),
            (101, 20260630, 0.0045),
            (101, 20260930, 0.0099),
            (103, 20250630, 0.0030)
        """
    )


def create_dim_date(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        create table dim_date (
            date_key INTEGER,
            date_day DATE
        )
        """
    )
    con.execute(
        """
        insert into dim_date values
            (20260816, DATE '2026-08-16'),
            (20260823, DATE '2026-08-23'),
            (20260830, DATE '2026-08-30')
        """
    )


def create_fact_class_nav_weekly(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        create table fact_class_nav_weekly (
            class_id BIGINT,
            date_key INTEGER,
            nav      DECIMAL(18,4)
        )
        """
    )
    # Out of order on purpose. Classes 101 and 502 represent the two ranked funds of
    # the same category. Class 101 has no NAV in the week of 20260823 and
    # class 103 has none at all.
    con.execute(
        """
        insert into fact_class_nav_weekly values
            (101, 20260830, 10.25),
            (102, 20260823, 99.0),
            (101, 20260816, 10.0),
            (502, 20260830, 22.0),
            (502, 20260816, 20.0)
        """
    )


def create_fact_estr_weekly(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        create table fact_estr_weekly (
            date_key   INTEGER,
            estr_date  DATE,
            estr_index DOUBLE
        )
        """
    )
    con.execute(
        """
        insert into fact_estr_weekly values
            (20260830, DATE '2026-08-28', 109.68),
            (20260823, DATE '2026-08-21', 109.64)
        """
    )


def create_fact_nav_daily(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        create table fact_nav_daily (
            class_id BIGINT,
            date_key INTEGER
        )
        """
    )
    # Fund 9990-0 reports in July (class 103) and August; no fund does in June.
    con.execute(
        """
        insert into fact_nav_daily values
            (103, 20260731),
            (101, 20260828),
            (101, 20260831),
            (502, 20260831)
        """
    )


def create_meta_source_files(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        create table meta_source_files (
            source        VARCHAR,
            source_key    VARCHAR,
            period        VARCHAR,
            url           VARCHAR,
            file_name     VARCHAR,
            sha256        VARCHAR,
            downloaded_at TIMESTAMP WITH TIME ZONE
        )
        """
    )
    con.execute(
        """
        insert into meta_source_files values
            ('cnmv', '202606', '202606', 'https://example.org/06', 'cnmv_202606.zip', 'aa06', TIMESTAMPTZ '2026-11-14 10:00:00+00'),
            ('cnmv', '202607', '202607', 'https://example.org/07', 'cnmv_202607.zip', 'aa07', TIMESTAMPTZ '2026-11-14 10:00:00+00'),
            ('cnmv', '202608', '202608', 'https://example.org/08', 'cnmv_202608.zip', 'aa08', TIMESTAMPTZ '2026-11-14 10:00:00+00'),
            ('ecb', 'B.EU000A2QQF08.CI', NULL, 'https://example.org/ci', 'estr_ci.csv', 'bbci', TIMESTAMPTZ '2026-12-15 10:00:00+00'),
            ('ecb', 'B.EU000A2QQF16.CR', NULL, 'https://example.org/cr', 'estr_cr.csv', 'bbcr', TIMESTAMPTZ '2026-12-15 10:00:00+00')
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
    create_meta_test_results(con)
    create_fact_market_fee_and_aum(con)
    create_mart_fund_panorama(con)
    create_fact_fund_quarterly_metrics(con)
    create_dim_date(con)
    create_fact_class_nav_weekly(con)
    create_fact_estr_weekly(con)
    create_fact_nav_daily(con)
    create_meta_source_files(con)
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
