"""Parameterised read-only queries over the Gold layer."""

from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path
from typing import TypedDict

import duckdb

# Canonical public fund ID: <registration>-<compartment>, no leading zeros.
# At most 18 digits each, so both always fit in Gold's BIGINT.
FUND_ID_PATTERN = r"^[1-9][0-9]{0,17}-(0|[1-9][0-9]{0,17})$"
_FUND_ID = re.compile(FUND_ID_PATTERN)
SEARCH_LIMIT_DEFAULT = 20
SEARCH_LIMIT_MAX = 100
# The API runs in 512 MB; the rest is for Python and concurrent requests.
DUCKDB_MEMORY_LIMIT = "256MB"
DUCKDB_THREADS = 2


class FundSearchResult(TypedDict):
    fund_id: str
    display_name: str
    manager_group_name: str
    vocation: str
    is_active: bool
    is_in_panorama: bool


def connect(gold_dir: Path) -> duckdb.DuckDBPyConnection:
    """In-memory connection with one view per Gold Parquet file."""
    con = duckdb.connect(
        config={"memory_limit": DUCKDB_MEMORY_LIMIT, "threads": DUCKDB_THREADS}
    )
    for path in sorted(gold_dir.glob("*.parquet")):
        con.read_parquet(str(path)).create_view(path.stem)
    return con


def resolve_fund_id(con: duckdb.DuckDBPyConnection, fund_id: str) -> int | None:
    """Public fund ID -> internal compartment_id, or None if malformed or unknown."""
    if not _FUND_ID.fullmatch(fund_id):
        return None
    registration, compartment = fund_id.split("-")
    row = con.execute(
        """
        select compartment_id
        from dim_compartment
        where registration_number = ? and compartment_number = ?
        """,
        [int(registration), int(compartment)],
    ).fetchone()
    return None if row is None else row[0]


def resolve_class(
    con: duckdb.DuckDBPyConnection, compartment_id: int, class_number: int
) -> int | None:
    """(compartment_id, class_number) -> internal class_id, or None if not in that fund."""
    row = con.execute(
        """
        select class_id
        from dim_class
        where compartment_id = ? and class_number = ?
        """,
        [compartment_id, class_number],
    ).fetchone()
    return None if row is None else row[0]


def _clamp_limit(limit: int) -> int:
    """Cap a list limit at SEARCH_LIMIT_MAX; below 1 is a caller error."""
    if limit < 1:
        raise ValueError(f"limit must be at least 1, got {limit}")
    return min(limit, SEARCH_LIMIT_MAX)


_SEARCH_FUNDS_SQL = """
with matches as (
    select d.compartment_id, d.registration_number, d.compartment_number,
           d.display_name, d.manager_group_name, d.vocation
    from dim_compartment d
    where contains(strip_accents(lower(d.display_name)), strip_accents(lower($q)))
       or contains(strip_accents(lower(d.manager_name)), strip_accents(lower($q)))
       or contains(strip_accents(lower(d.manager_group_name)), strip_accents(lower($q)))
       or exists (
            select 1
            from dim_class c
            where c.compartment_id = d.compartment_id and c.isin = upper($q)
       )
),
fund_status as (
    select c.compartment_id,
           bool_or(coalesce(s.is_active, false)) as is_active,
           bool_or(coalesce(s.is_in_panorama, false)) as is_in_panorama
    from dim_class c
    left join mart_fund_class_status s using (class_id)
    group by c.compartment_id
),
aum_at_cutoff as (
    select f.compartment_id, f.aum
    from fact_compartment_monthly f
    join meta_run r on f.date_key = cast(strftime(r.as_of_date, '%Y%m%d') as integer)
)
select m.registration_number || '-' || m.compartment_number as fund_id,
       m.display_name,
       m.manager_group_name,
       m.vocation,
       coalesce(st.is_active, false) as is_active,
       coalesce(st.is_in_panorama, false) as is_in_panorama
from matches m
left join fund_status st using (compartment_id)
left join aum_at_cutoff a using (compartment_id)
order by is_active desc, a.aum desc nulls last, m.display_name, m.compartment_id
limit $limit
"""


def search_funds(
    con: duckdb.DuckDBPyConnection, q: str, limit: int = SEARCH_LIMIT_DEFAULT
) -> list[FundSearchResult]:
    """Funds whose name, manager or group contains q (accent/case-insensitive), or with ISIN q."""
    term = q.strip()
    if not term:
        return []
    rows = con.execute(
        _SEARCH_FUNDS_SQL, {"q": term, "limit": _clamp_limit(limit)}
    ).fetchall()
    return [
        FundSearchResult(
            fund_id=row[0],
            display_name=row[1],
            manager_group_name=row[2],
            vocation=row[3],
            is_active=row[4],
            is_in_panorama=row[5],
        )
        for row in rows
    ]


class FundHeader(TypedDict):
    fund_id: str
    display_name: str
    manager_name: str
    manager_group_name: str
    depositary_name: str
    vocation: str
    is_active: bool
    is_in_panorama: bool
    default_class_number: int


# default_class_number: representative class, else lowest active, else lowest.
_GET_FUND_SQL = """
with fund_classes as (
    select c.compartment_id,
           c.class_number,
           coalesce(s.is_active, false) as is_active,
           coalesce(s.is_representative, false) as is_representative,
           coalesce(s.is_in_panorama, false) as is_in_panorama
    from dim_class c
    left join mart_fund_class_status s using (class_id)
    where c.compartment_id = $compartment_id
),
class_summary as (
    select compartment_id,
           bool_or(is_active) as is_active,
           bool_or(is_in_panorama) as is_in_panorama,
           first(
               class_number
               order by is_representative desc, is_active desc, class_number
           ) as default_class_number
    from fund_classes
    group by compartment_id
)
select d.registration_number || '-' || d.compartment_number as fund_id,
       d.display_name,
       d.manager_name,
       d.manager_group_name,
       d.depositary_name,
       d.vocation,
       cs.is_active,
       cs.is_in_panorama,
       cs.default_class_number
from dim_compartment d
join class_summary cs using (compartment_id)
"""


def get_fund(con: duckdb.DuckDBPyConnection, fund_id: str) -> FundHeader | None:
    """Fund header and default share class, or None if malformed or unknown."""
    compartment_id = resolve_fund_id(con, fund_id)
    if compartment_id is None:
        return None
    row = con.execute(_GET_FUND_SQL, {"compartment_id": compartment_id}).fetchone()
    if row is None:
        raise RuntimeError(f"Gold is inconsistent: fund {fund_id} has no share class")
    return FundHeader(
        fund_id=row[0],
        display_name=row[1],
        manager_name=row[2],
        manager_group_name=row[3],
        depositary_name=row[4],
        vocation=row[5],
        is_active=row[6],
        is_in_panorama=row[7],
        default_class_number=row[8],
    )


class ShareClass(TypedDict):
    class_number: int
    class_name: str
    isin: str
    class_currency_code: str
    is_active: bool
    is_representative: bool
    status: str | None
    status_reason: str | None
    total_expense_ratio_rate: float | None
    total_expense_ratio_date: date | None


_LIST_CLASSES_SQL = """
with latest_ter as (
    select f.class_id,
           max(f.date_key) as date_key,
           arg_max(f.total_expense_ratio_rate, f.date_key) as ter
    from fact_fund_quarterly_metrics f
    join meta_run r on f.date_key <= cast(strftime(r.as_of_date, '%Y%m%d') as integer)
    group by f.class_id
)
select c.class_number,
       c.class_name,
       c.isin,
       c.class_currency_code,
       coalesce(s.is_active, false) as is_active,
       coalesce(s.is_representative, false) as is_representative,
       s.status,
       s.status_reason,
       t.ter,
       cast(strptime(cast(t.date_key as varchar), '%Y%m%d') as date) as ter_date
from dim_class c
left join mart_fund_class_status s using (class_id)
left join latest_ter t using (class_id)
where c.compartment_id = $compartment_id
order by c.class_number
"""


def list_classes(
    con: duckdb.DuckDBPyConnection, fund_id: str
) -> list[ShareClass] | None:
    """Every share class of a fund, active or not, or None if the fund is unknown."""
    compartment_id = resolve_fund_id(con, fund_id)
    if compartment_id is None:
        return None
    rows = con.execute(_LIST_CLASSES_SQL, {"compartment_id": compartment_id}).fetchall()
    return [
        ShareClass(
            class_number=row[0],
            class_name=row[1],
            isin=row[2],
            class_currency_code=row[3],
            is_active=row[4],
            is_representative=row[5],
            status=row[6],
            status_reason=row[7],
            total_expense_ratio_rate=row[8],
            total_expense_ratio_date=row[9],
        )
        for row in rows
    ]


def get_class(
    con: duckdb.DuckDBPyConnection, fund_id: str, class_number: int
) -> ShareClass | None:
    """One share class, or None if unknown; never falls back to another class."""
    for share_class in list_classes(con, fund_id) or []:
        if share_class["class_number"] == class_number:
            return share_class
    return None


class NavPoint(TypedDict):
    week_end_date: date
    nav: float


_GET_CLASS_NAV_SQL = """
select d.date_day as week_end_date, cast(f.nav as double) as nav
from fact_class_nav_weekly f
join dim_date d using (date_key)
where f.class_id = $class_id
order by d.date_day
"""


def get_class_nav(
    con: duckdb.DuckDBPyConnection, fund_id: str, class_number: int
) -> list[NavPoint] | None:
    """Weekly NAV of a share class, oldest first, or None if the class is unknown."""
    compartment_id = resolve_fund_id(con, fund_id)
    if compartment_id is None:
        return None
    class_id = resolve_class(con, compartment_id, class_number)
    if class_id is None:
        return None
    rows = con.execute(_GET_CLASS_NAV_SQL, {"class_id": class_id}).fetchall()
    return [NavPoint(week_end_date=row[0], nav=row[1]) for row in rows]


class EstrPoint(TypedDict):
    week_end_date: date
    estr_date: date
    estr_index: float


_GET_ESTR_INDEX_SQL = """
select d.date_day as week_end_date, f.estr_date, f.estr_index
from fact_estr_weekly f
join dim_date d using (date_key)
order by d.date_day
"""


def get_estr_index(con: duckdb.DuckDBPyConnection) -> list[EstrPoint]:
    """Weekly compounded €STR index, oldest first."""
    rows = con.execute(_GET_ESTR_INDEX_SQL).fetchall()
    return [
        EstrPoint(week_end_date=row[0], estr_date=row[1], estr_index=row[2])
        for row in rows
    ]


class WatchlistItem(TypedDict):
    rnk: int
    fund_id: str
    display_name: str
    vocation: str
    cagr_3y: float
    max_drawdown_3y: float
    sortino_3y: float


# dbt selects and ranks the funds; the API only reads the result.
_LIST_WATCHLIST_SQL = """
select p.rnk,
       d.registration_number || '-' || d.compartment_number as fund_id,
       d.display_name,
       d.vocation,
       p.cagr_3y,
       p.max_drawdown_3y,
       p.sortino_3y
from mart_fund_panorama p
join dim_compartment d using (compartment_id)
where p.watchlist_status = 'selected'
order by p.rnk
"""


def list_watchlist(con: duckdb.DuckDBPyConnection) -> list[WatchlistItem]:
    """Funds selected for the watchlist, best rank first."""
    rows = con.execute(_LIST_WATCHLIST_SQL).fetchall()
    return [
        WatchlistItem(
            rnk=row[0],
            fund_id=row[1],
            display_name=row[2],
            vocation=row[3],
            cagr_3y=row[4],
            max_drawdown_3y=row[5],
            sortino_3y=row[6],
        )
        for row in rows
    ]


class RunMeta(TypedDict):
    as_of_period: str
    as_of_date: date
    built_at: datetime
    total_aum_managed: float
    n_manager_groups_active: int
    n_funds_active: int
    n_months: int


_GET_META_SQL = """
with cutoff as (
    select as_of_period,
           as_of_date,
           built_at,
           cast(strftime(as_of_date, '%Y%m%d') as integer) as date_key
    from meta_run
)
select c.as_of_period,
       c.as_of_date,
       c.built_at,
       m.total_aum_managed,
       m.n_manager_groups_active,
       (
           select count(distinct cl.compartment_id)
           from dim_class cl
           join mart_fund_class_status s using (class_id)
           where s.is_active
       ) as n_funds_active,
       (
           select count(*)
           from fact_market_fee_and_aum f
           where f.date_key <= c.date_key
       ) as n_months
from cutoff c
join fact_market_fee_and_aum m on m.date_key = c.date_key
"""


def get_meta(con: duckdb.DuckDBPyConnection) -> RunMeta:
    """Cut-off, build time and landing-page headline figures at the cut-off."""
    row = con.execute(_GET_META_SQL).fetchone()
    if row is None:
        raise RuntimeError(
            "Gold is incomplete: meta_run is empty or has no market row at its cut-off"
        )
    return RunMeta(
        as_of_period=row[0],
        as_of_date=row[1],
        built_at=row[2],
        total_aum_managed=row[3],
        n_manager_groups_active=row[4],
        n_funds_active=row[5],
        n_months=row[6],
    )
