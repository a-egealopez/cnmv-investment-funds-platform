from datetime import UTC, datetime

import duckdb
import pytest
from fastapi.testclient import TestClient

from api import __version__, main
from tests.fixtures.build_gold_fixture import build_fixture


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    gold_dir = tmp_path_factory.mktemp("gold")
    build_fixture(gold_dir)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(main, "GOLD_EXPORT_DIR", gold_dir)
        with TestClient(main.app) as test_client:
            yield test_client


def test_health_returns_status_and_version(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "version": __version__,
        "commit": main.APP_COMMIT,
    }


def test_meta_returns_cutoff_and_headline_figures(client):
    response = client.get("/meta")
    assert response.status_code == 200
    body = response.json()
    # Same instant whatever the time zone of the machine running the tests.
    built_at = datetime.fromisoformat(body.pop("built_at"))
    assert built_at == datetime(2026, 12, 15, 15, 0, tzinfo=UTC)
    assert body == {
        "as_of_period": "202608",
        "as_of_date": "2026-08-31",
        "total_aum_managed": 493000000000.0,
        "n_manager_groups_active": 80,
        "n_funds_active": 5,
        "n_months": 2,
    }


def test_pipeline_returns_the_last_build(client):
    response = client.get("/pipeline")
    assert response.status_code == 200
    body = response.json()
    built_at = datetime.fromisoformat(body.pop("built_at"))
    assert built_at == datetime(2026, 12, 15, 15, 0, tzinfo=UTC)
    assert body == {
        "as_of_period": "202608",
        "tests_total": 297,
        "tests_passed": 296,
        "tests_warned": 1,
    }


def test_fund_returns_header_and_default_class(client):
    response = client.get("/funds/9994-0")
    assert response.status_code == 200
    assert response.json() == {
        "as_of_period": "202608",
        "fund_id": "9994-0",
        "display_name": "SELECCIÓN RENTA FIJA, FI",
        "manager_name": "NORTE GESTIÓN, SGIIC, S.A.",
        "manager_group_name": "GRUPO FICTICIO",
        "depositary_name": "BANCO FICTICIO, S.A.",
        "vocation": "Renta Fija Euro",
        "is_active": True,
        "is_in_panorama": True,
        "default_class_number": 2,
        "status": "in_panorama",
        "status_reason": None,
        "metrics": {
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
        },
        "peers": {
            "n_peers": 2,
            "peer_percentile": 1.0,
            "peer_quartile": 1,
            "star_rating": 5,
        },
    }


def test_fund_outside_panorama_returns_reason_and_no_metrics(client):
    response = client.get("/funds/9993-0")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "short_history"
    assert body["metrics"] is None
    assert body["peers"] is None


def test_peers_returns_ranked_funds_of_the_category(client):
    response = client.get("/funds/9990-0/peers")
    assert response.status_code == 200
    body = response.json()
    assert body["vocation"] == "Renta Fija Euro"
    assert body["count"] == 2
    assert [item["fund_id"] for item in body["items"]] == ["9994-0", "9990-0"]


def test_peer_growth_returns_the_median_since_the_base_week(client):
    response = client.get("/funds/9990-0/peers/growth?since=2026-08-16")
    assert response.status_code == 200
    body = response.json()
    assert body["vocation"] == "Renta Fija Euro"
    assert body["since"] == "2026-08-16"
    assert body["count"] == 2
    assert body["items"][-1] == {
        "week_end_date": "2026-08-30",
        "median_index": pytest.approx(106.25),
        "n_funds": 2,
    }


@pytest.mark.parametrize("query", ["", "?since=yesterday"])
def test_peer_growth_without_valid_date_returns_422(client, query):
    assert client.get(f"/funds/9990-0/peers/growth{query}").status_code == 422


def test_peers_of_unranked_fund_returns_empty_list(client):
    response = client.get("/funds/9995-0/peers")
    assert response.status_code == 200
    body = response.json()
    assert body["vocation"] == "Sin vocación"
    assert body["items"] == []


def test_sources_returns_files_of_the_fund(client):
    response = client.get("/funds/9990-0/sources")
    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 3
    assert [item["period"] for item in body["items"]] == ["202608", "202607", None]
    assert body["items"][0]["sha256"] == "aa08"


def test_fund_unknown_returns_404(client):
    response = client.get("/funds/9999-9")
    assert response.status_code == 404
    assert response.json() == {"detail": "Fund 9999-9 not found"}


@pytest.mark.parametrize(
    "fund_id", ["abc", "9990", "09990-0", "9990-0%0A", "9" * 50 + "-0"]
)
def test_fund_malformed_id_returns_422(client, fund_id):
    assert client.get(f"/funds/{fund_id}").status_code == 422


def test_search_returns_matching_funds(client):
    response = client.get("/funds", params={"q": "seleccion"})
    assert response.status_code == 200
    assert response.json() == {
        "as_of_period": "202608",
        "count": 1,
        "items": [
            {
                "fund_id": "9994-0",
                "display_name": "SELECCIÓN RENTA FIJA, FI",
                "manager_group_name": "GRUPO FICTICIO",
                "vocation": "Renta Fija Euro",
                "is_active": True,
                "is_in_panorama": True,
            }
        ],
    }


def test_search_applies_limit(client):
    body = client.get("/funds", params={"q": "example", "limit": 2}).json()
    assert body["count"] == 2
    assert [item["fund_id"] for item in body["items"]] == ["9990-0", "9993-0"]


@pytest.mark.parametrize("q", ["zzzz", "", "   "])
def test_search_without_results_returns_empty_list(client, q):
    response = client.get("/funds", params={"q": q})
    assert response.status_code == 200
    assert response.json() == {"as_of_period": "202608", "count": 0, "items": []}


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"q": "example", "limit": 0},
        {"q": "example", "limit": 101},
        {"q": "example", "limit": "abc"},
        {"q": "x" * 101},
    ],
)
def test_search_invalid_parameters_return_422(client, params):
    assert client.get("/funds", params=params).status_code == 422


def test_watchlist_returns_selected_funds_by_rank(client):
    response = client.get("/watchlist")
    assert response.status_code == 200
    assert response.json() == {
        "as_of_period": "202608",
        "count": 2,
        "items": [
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
        ],
    }


def test_classes_returns_every_class_of_the_fund(client):
    response = client.get("/funds/9990-0/classes")
    assert response.status_code == 200
    body = response.json()
    assert body["as_of_period"] == "202608"
    assert body["fund_id"] == "9990-0"
    assert body["count"] == 3
    assert [item["class_number"] for item in body["items"]] == [1, 2, 3]


def test_class_returns_the_requested_class(client):
    response = client.get("/funds/9990-0/classes/2")
    assert response.status_code == 200
    assert response.json() == {
        "as_of_period": "202608",
        "fund_id": "9990-0",
        "class_number": 2,
        "class_name": "CLASE I",
        "isin": "ES0999000020",
        "class_currency_code": "USD",
        "is_active": True,
        "is_representative": False,
        "status": "other_currency",
        "status_reason": "Class currency is not EUR",
        "total_expense_ratio_rate": None,
        "total_expense_ratio_date": None,
    }


def test_class_nav_returns_weekly_series(client):
    response = client.get("/funds/9990-0/classes/1/nav")
    assert response.status_code == 200
    assert response.json() == {
        "as_of_period": "202608",
        "fund_id": "9990-0",
        "class_number": 1,
        "count": 2,
        "items": [
            {"week_end_date": "2026-08-16", "nav": 10.0},
            {"week_end_date": "2026-08-30", "nav": 10.25},
        ],
    }


def test_class_nav_without_data_returns_empty_list(client):
    response = client.get("/funds/9990-0/classes/3/nav")
    assert response.status_code == 200
    assert response.json()["items"] == []


@pytest.mark.parametrize(
    ("path", "detail"),
    [
        ("/funds/9999-9/classes", "Fund 9999-9 not found"),
        ("/funds/9999-9/peers", "Fund 9999-9 not found"),
        ("/funds/9999-9/peers/growth?since=2026-08-16", "Fund 9999-9 not found"),
        ("/funds/9999-9/sources", "Fund 9999-9 not found"),
        ("/funds/9990-0/classes/4", "Class 4 of fund 9990-0 not found"),
        ("/funds/9990-0/classes/4/nav", "Class 4 of fund 9990-0 not found"),
        ("/funds/9999-9/classes/1/nav", "Class 1 of fund 9999-9 not found"),
    ],
)
def test_unknown_fund_or_class_returns_404(client, path, detail):
    response = client.get(path)
    assert response.status_code == 404
    assert response.json() == {"detail": detail}


@pytest.mark.parametrize("class_number", ["abc", "-1", "9" * 50])
@pytest.mark.parametrize("suffix", ["", "/nav"])
def test_class_malformed_number_returns_422(client, class_number, suffix):
    response = client.get(f"/funds/9990-0/classes/{class_number}{suffix}")
    assert response.status_code == 422


def test_estr_returns_weekly_index(client):
    response = client.get("/benchmark/estr")
    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 2
    assert body["items"][-1] == {
        "week_end_date": "2026-08-30",
        "estr_date": "2026-08-28",
        "estr_index": 109.68,
    }


def test_startup_fails_without_gold(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "GOLD_EXPORT_DIR", tmp_path)
    with pytest.raises(duckdb.CatalogException), TestClient(main.app):
        pass
