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
        "n_funds_active": 4,
        "n_months": 2,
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
    }


def test_fund_unknown_returns_404(client):
    response = client.get("/funds/9999-9")
    assert response.status_code == 404
    assert response.json() == {"detail": "Fund 9999-9 not found"}


@pytest.mark.parametrize("fund_id", ["abc", "9990", "09990-0", "9990-0%0A"])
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


def test_startup_fails_without_gold(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "GOLD_EXPORT_DIR", tmp_path)
    with pytest.raises(duckdb.CatalogException), TestClient(main.app):
        pass
