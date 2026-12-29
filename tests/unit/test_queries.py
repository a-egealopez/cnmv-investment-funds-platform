from datetime import UTC, date, datetime

import duckdb
import pytest

from api import queries
from tests.fixtures.build_gold_fixture import build_fixture


@pytest.fixture(scope="session")
def con(tmp_path_factory):
    gold_dir = tmp_path_factory.mktemp("gold")
    build_fixture(gold_dir)
    connection = queries.connect(gold_dir)
    yield connection
    connection.close()


@pytest.mark.parametrize(
    ("fund_id", "expected"),
    [("9990-0", 1), ("9992-1", 3), ("9994-0", 5)],
)
def test_resolve_fund_id_returns_compartment_id(con, fund_id, expected):
    assert queries.resolve_fund_id(con, fund_id) == expected


@pytest.mark.parametrize("fund_id", ["9992-0", "9999-9", "9" * 18 + "-0"])
def test_resolve_fund_id_unknown_returns_none(con, fund_id):
    assert queries.resolve_fund_id(con, fund_id) is None


@pytest.mark.parametrize(
    "fund_id",
    [
        "abc",
        "9990",
        "9990-0-0",
        "09990-0",
        "9990-00",
        " 9990-0",
        "9990-0\n",
        "+9990-0",
        "٩٩٩٠-٠",
        "",
        "9" * 19 + "-0",
        "9990-" + "9" * 19,
    ],
)
def test_resolve_fund_id_malformed_returns_none(con, fund_id):
    assert queries.resolve_fund_id(con, fund_id) is None


@pytest.mark.parametrize(
    ("compartment_id", "class_number", "expected"),
    [
        (1, 1, 101),
        (1, 3, 103),
        (2, 0, 200),
        (3, 0, 300),
    ],
)
def test_resolve_class_returns_class_id(con, compartment_id, class_number, expected):
    assert queries.resolve_class(con, compartment_id, class_number) == expected


@pytest.mark.parametrize(
    ("compartment_id", "class_number"),
    [
        (1, 4),
        (1, 0),
        (4, 0),
        (99, 1),
        (1, -1),
    ],
)
def test_resolve_class_not_in_fund_returns_none(con, compartment_id, class_number):
    assert queries.resolve_class(con, compartment_id, class_number) is None


def _ids(results):
    return [r["fund_id"] for r in results]


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("seleccion", ["9994-0"]),
        ("SELECCIÓN", ["9994-0"]),
        (" seleccion ", ["9994-0"]),
        ("norte gestion", ["9994-0", "9990-0"]),
        ("ficticio", ["9994-0", "9990-0"]),
        ("ES0999000020", ["9990-0"]),
        ("es0999000020", ["9990-0"]),
    ],
)
def test_search_funds_matches(con, q, expected):
    assert _ids(queries.search_funds(con, q)) == expected


def test_search_funds_orders_active_then_aum_at_cutoff_then_name(con):
    assert _ids(queries.search_funds(con, "example")) == [
        "9990-0",
        "9993-0",
        "9992-1",
        "9991-0",
    ]


def test_search_funds_returns_gold_named_fields(con):
    assert queries.search_funds(con, "closed") == [
        {
            "fund_id": "9991-0",
            "display_name": "EXAMPLE CLOSED, FI",
            "manager_group_name": "ALFA",
            "vocation": "Global",
            "is_active": False,
            "is_in_panorama": False,
        }
    ]


@pytest.mark.parametrize(
    "q", ["N/D", "%", "_", "'; drop table dim_compartment; --", "", "   "]
)
def test_search_funds_no_results(con, q):
    assert queries.search_funds(con, q) == []


def test_search_funds_injection_leaves_tables_intact(con):
    queries.search_funds(con, "'; drop table dim_compartment; --")
    assert con.execute("select count(*) from dim_compartment").fetchone() == (6,)


def test_search_funds_applies_limit(con):
    assert _ids(queries.search_funds(con, "example", limit=2)) == ["9990-0", "9993-0"]


def test_search_funds_rejects_limit_below_one(con):
    with pytest.raises(ValueError):
        queries.search_funds(con, "example", limit=0)


@pytest.mark.parametrize(
    ("limit", "expected"), [(1, 1), (20, 20), (100, 100), (1000, 100)]
)
def test_clamp_limit(limit, expected):
    assert queries._clamp_limit(limit) == expected


def test_get_fund_returns_gold_named_fields(con):
    assert queries.get_fund(con, "9990-0") == {
        "fund_id": "9990-0",
        "display_name": "EXAMPLE FIXED INCOME, FI",
        "manager_name": "NORTE GESTIÓN, SGIIC, S.A.",
        "manager_group_name": "GRUPO FICTICIO",
        "depositary_name": "BANCO FICTICIO, S.A.",
        "vocation": "Renta Fija Euro",
        "is_active": True,
        "is_in_panorama": True,
        "default_class_number": 1,
        "status": "in_panorama",
        "status_reason": None,
    }


@pytest.mark.parametrize(
    ("fund_id", "is_active", "is_in_panorama", "default_class_number"),
    [
        ("9994-0", True, True, 2),  # representative, although class 1 is active
        ("9993-0", True, False, 2),  # no representative: lowest active
        ("9991-0", False, False, 0),  # none active: lowest
    ],
)
def test_get_fund_status_and_default_class(
    con, fund_id, is_active, is_in_panorama, default_class_number
):
    fund = queries.get_fund(con, fund_id)
    assert fund is not None
    assert fund["is_active"] is is_active
    assert fund["is_in_panorama"] is is_in_panorama
    assert fund["default_class_number"] == default_class_number


@pytest.mark.parametrize("fund_id", ["9999-9", "abc"])
def test_get_fund_unknown_or_malformed_returns_none(con, fund_id):
    assert queries.get_fund(con, fund_id) is None


def test_get_meta_returns_cutoff_and_headline_figures(con):
    assert queries.get_meta(con) == {
        "as_of_period": "202608",
        "as_of_date": date(2026, 8, 31),
        "built_at": datetime(2026, 12, 15, 15, 0, tzinfo=UTC),
        "total_aum_managed": 493000000000.0,
        "n_manager_groups_active": 80,
        "n_funds_active": 5,
        "n_months": 2,
    }


def test_get_meta_fails_loudly_without_market_row_at_cutoff(tmp_path):
    build_fixture(tmp_path)
    connection = queries.connect(tmp_path)
    connection.execute(
        "create or replace view meta_run as "
        "select '202612' as as_of_period, date '2026-12-31' as as_of_date, "
        "current_timestamp as built_at"
    )
    with pytest.raises(RuntimeError):
        queries.get_meta(connection)
    connection.close()


def test_get_build_status_returns_the_tests_of_this_build(con):
    assert queries.get_build_status(con) == {
        "as_of_period": "202608",
        "built_at": datetime(2026, 12, 15, 15, 0, tzinfo=UTC),
        "tests_total": 297,
        "tests_passed": 296,
        "tests_warned": 1,
    }


def test_get_build_status_ignores_the_tests_of_another_build(tmp_path):
    build_fixture(tmp_path)
    connection = queries.connect(tmp_path)
    connection.execute(
        "create or replace view meta_run as "
        "select '202609' as as_of_period, current_timestamp as built_at"
    )
    status = queries.get_build_status(connection)
    connection.close()
    assert status["as_of_period"] == "202609"
    assert status["tests_total"] is None
    assert status["tests_passed"] is None


def test_list_watchlist_returns_selected_funds_by_rank(con):
    assert queries.list_watchlist(con) == [
        {
            "rnk": 1,
            "fund_id": "9994-0",
            "display_name": "SELECCIÓN RENTA FIJA, FI",
            "vocation": "Renta Fija Euro",
            "cagr_3y": 0.05,
            "max_drawdown_3y": 0.02,
            "sortino_3y": 1.9,
        },
        {
            "rnk": 2,
            "fund_id": "9992-1",
            "display_name": "EXAMPLE UMBRELLA, FI · EXAMPLE UMBRELLA/COMPARTMENT B",
            "vocation": "Renta Variable Internacional",
            "cagr_3y": 0.12,
            "max_drawdown_3y": 0.08,
            "sortino_3y": 3.1,
        },
    ]


def test_list_classes_returns_every_class_in_order(con):
    classes = queries.list_classes(con, "9990-0")
    assert classes is not None
    assert [c["class_number"] for c in classes] == [1, 2, 3]
    assert [c["is_active"] for c in classes] == [True, True, False]


def test_list_classes_keeps_class_without_status(con):
    classes = queries.list_classes(con, "9991-0")
    assert classes is not None
    assert classes[0]["class_number"] == 0
    assert classes[0]["is_active"] is False
    assert classes[0]["status"] is None


def test_list_classes_unknown_fund_returns_none(con):
    assert queries.list_classes(con, "9999-9") is None


def test_get_class_returns_latest_ter_up_to_cutoff(con):
    assert queries.get_class(con, "9990-0", 1) == {
        "class_number": 1,
        "class_name": "CLASE A",
        "isin": "ES0999000010",
        "class_currency_code": "EUR",
        "is_active": True,
        "is_representative": True,
        "status": "in_panorama",
        "status_reason": None,
        "total_expense_ratio_rate": 0.0045,
        "total_expense_ratio_date": date(2026, 6, 30),
    }


def test_get_class_without_ter_returns_none_values(con):
    share_class = queries.get_class(con, "9990-0", 2)
    assert share_class is not None
    assert share_class["total_expense_ratio_rate"] is None
    assert share_class["total_expense_ratio_date"] is None


@pytest.mark.parametrize(
    ("fund_id", "class_number"), [("9990-0", 4), ("9993-0", 0), ("9999-9", 1)]
)
def test_get_class_unknown_returns_none(con, fund_id, class_number):
    assert queries.get_class(con, fund_id, class_number) is None


def test_get_class_nav_returns_own_weeks_oldest_first(con):
    points = queries.get_class_nav(con, "9990-0", 1)
    assert points is not None
    assert points == [
        {"week_end_date": date(2026, 8, 16), "nav": 10.0},
        {"week_end_date": date(2026, 8, 30), "nav": 10.25},
    ]
    assert isinstance(points[0]["nav"], float)  # Gold stores a DECIMAL


def test_get_class_nav_known_class_without_nav_returns_empty_list(con):
    assert queries.get_class_nav(con, "9990-0", 3) == []


@pytest.mark.parametrize(
    ("fund_id", "class_number"), [("9990-0", 4), ("9999-9", 1), ("abc", 1)]
)
def test_get_class_nav_unknown_returns_none(con, fund_id, class_number):
    assert queries.get_class_nav(con, fund_id, class_number) is None


def test_get_estr_index_returns_weeks_oldest_first(con):
    assert queries.get_estr_index(con) == [
        {
            "week_end_date": date(2026, 8, 23),
            "estr_date": date(2026, 8, 21),
            "estr_index": 109.64,
        },
        {
            "week_end_date": date(2026, 8, 30),
            "estr_date": date(2026, 8, 28),
            "estr_index": 109.68,
        },
    ]


def test_get_fund_profile_adds_metrics_and_peer_position(con):
    profile = queries.get_fund_profile(con, "9994-0")
    assert profile is not None
    assert profile["default_class_number"] == 2
    assert profile["metrics"] == {
        "ret_1y": 0.03,
        "vol_1y": 0.01,
        "max_drawdown_1y": 0.005,
        "cagr_3y": 0.05,
        "vol_3y": 0.02,
        "max_drawdown_3y": 0.02,
        "sortino_3y": 1.9,
        "cagr_5y": 0.04,
        "vol_5y": 0.03,
        "max_drawdown_5y": 0.06,
        "sortino_5y": 1.2,
        "srri_like_class": 3,
        "sortino_status_3y": "ok",
        "aum": 250000000.0,
        "participants": 8400,
    }
    assert profile["peers"] == {
        "n_peers": 2,
        "peer_percentile": 1.0,
        "peer_quartile": 1,
        "star_rating": 5,
    }


def test_get_fund_profile_unranked_fund_has_metrics_but_no_peers(con):
    profile = queries.get_fund_profile(con, "9995-0")
    assert profile is not None
    assert profile["peers"] is None
    assert profile["metrics"] is not None
    assert profile["metrics"]["cagr_3y"] == 0.03
    assert profile["metrics"]["cagr_5y"] is None


def test_get_fund_profile_outside_panorama_explains_why(con):
    profile = queries.get_fund_profile(con, "9993-0")
    assert profile is not None
    assert profile["metrics"] is None
    assert profile["peers"] is None
    assert profile["status"] == "short_history"
    assert profile["status_reason"] == "Short history"


def test_get_fund_profile_unknown_returns_none(con):
    assert queries.get_fund_profile(con, "9999-9") is None


def test_list_fund_peers_returns_own_category_best_first(con):
    peers = queries.list_fund_peers(con, "9990-0")
    assert peers is not None
    assert _ids(peers) == ["9994-0", "9990-0"]
    assert peers[0] == {
        "fund_id": "9994-0",
        "display_name": "SELECCIÓN RENTA FIJA, FI",
        "peer_percentile": 1.0,
        "cagr_3y": 0.05,
        "vol_3y": 0.02,
        "max_drawdown_3y": 0.02,
        "sortino_3y": 1.9,
    }


@pytest.mark.parametrize("fund_id", ["9995-0", "9993-0", "9991-0"])
def test_list_fund_peers_unranked_fund_returns_empty_list(con, fund_id):
    assert queries.list_fund_peers(con, fund_id) == []


def test_list_fund_peers_unknown_returns_none(con):
    assert queries.list_fund_peers(con, "9999-9") is None


def test_get_peer_growth_is_the_median_of_the_growth_of_each_fund(con):
    # From the same base week, one fund grows to 102.5 and the other to 110.
    assert queries.get_peer_growth(con, "9990-0", date(2026, 8, 16)) == [
        {"week_end_date": date(2026, 8, 16), "median_index": 100.0, "n_funds": 2},
        {
            "week_end_date": date(2026, 8, 30),
            "median_index": pytest.approx(106.25),
            "n_funds": 2,
        },
    ]


@pytest.mark.parametrize(
    ("fund_id", "since"),
    [
        ("9995-0", date(2026, 8, 16)),  # not ranked
        ("9990-0", date(2026, 8, 23)),  # no peer has a NAV that week
    ],
)
def test_get_peer_growth_without_peers_returns_empty_list(con, fund_id, since):
    assert queries.get_peer_growth(con, fund_id, since) == []


def test_get_peer_growth_unknown_returns_none(con):
    assert queries.get_peer_growth(con, "9999-9", date(2026, 8, 16)) is None


def test_list_source_files_keeps_only_months_of_the_fund(con):
    files = queries.list_source_files(con, "9990-0")
    assert files is not None
    assert [f["source_key"] for f in files] == ["202608", "202607", "B.EU000A2QQF08.CI"]
    assert files[0] == {
        "source": "cnmv",
        "source_key": "202608",
        "period": "202608",
        "file_name": "cnmv_202608.zip",
        "url": "https://example.org/08",
        "sha256": "aa08",
        "downloaded_at": datetime(2026, 11, 14, 10, 0, tzinfo=UTC),
    }


def test_list_source_files_unknown_returns_none(con):
    assert queries.list_source_files(con, "9999-9") is None


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM read_csv('/etc/passwd')",
        "COPY (SELECT 1) TO 'leak.csv'",
        "SET threads = 1",
    ],
)
def test_connection_is_locked(con, sql):
    with pytest.raises((duckdb.PermissionException, duckdb.InvalidInputException)):
        con.execute(sql)
