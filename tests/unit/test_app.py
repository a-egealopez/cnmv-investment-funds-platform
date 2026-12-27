"""Web app tests: the pages run against the real API over the Gold fixture."""

import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests
import streamlit as st
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from api import main
from tests.fixtures.build_gold_fixture import build_fixture

APP_DIR = Path(__file__).resolve().parents[2] / "app"
# `streamlit run` puts the script's folder on the path; the tests do the same.
sys.path.append(str(APP_DIR))

import charts
import client
import components


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    gold_dir = tmp_path_factory.mktemp("gold")
    build_fixture(gold_dir)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(main, "GOLD_EXPORT_DIR", gold_dir)
        with TestClient(main.app) as test_client:
            yield test_client


@pytest.fixture(autouse=True)
def empty_cache():
    st.cache_data.clear()


@pytest.fixture
def app(api, monkeypatch):
    def get(url, params=None, timeout=None):
        return api.get(url.removeprefix(client.API_URL), params=params)

    monkeypatch.setattr(client.requests, "get", get)
    return AppTest.from_file(str(APP_DIR / "streamlit_app.py"), default_timeout=30)


def _response(status_code, body=b"{}"):
    response = requests.Response()
    response.status_code = status_code
    response._content = body
    return response


def test_home_shows_header_figures_examples_and_watchlist(app):
    app.run()
    assert not app.exception
    assert app.caption[0].value == "Data as of 31 August 2026 · v2.0.0"
    assert [metric.value for metric in app.metric] == ["€493bn", "5", "80", "2"]
    assert app.caption[1].value == (
        "Last build 15 December 2026 · Data cut-off August 2026 · "
        "296 of 297 data quality tests passed, 1 warning"
    )
    assert len(app.page_link) == 3
    watchlist = app.dataframe[0].value
    assert list(watchlist["rank"]) == [1, 2]
    assert list(watchlist["return"]) == [0.05, 0.12]
    # The API gives the fall as a positive number; the page shows it as a loss.
    assert list(watchlist["drawdown"]) == [-0.02, -0.08]
    assert list(watchlist["sortino"]) == [1.9, 3.1]


def test_search_lists_inactive_funds_last_with_a_badge(app):
    app.query_params["q"] = "example"
    app.run()
    assert not app.exception
    results = app.dataframe[0].value
    assert [list(status) for status in results["status"]] == [
        ["Active"],
        ["Active"],
        ["Active"],
        ["Inactive"],
    ]
    assert list(results["peers"]) == ["Yes", "No", "Yes", "No"]
    # The results replace the watchlist and the figures.
    assert len(app.dataframe) == 1
    assert not app.metric


def test_search_without_results_says_so(app):
    app.run()
    app.text_input(key="q").set_value("zzzz").run()
    assert not app.exception
    assert "No funds match" in app.info[0].value


def test_fund_link_opens_the_fund(app):
    app.run()
    app.query_params["fund"] = "9994-0"
    app.switch_page("app_pages/fund.py").run()
    assert not app.exception
    assert app.title[0].value == "SELECCIÓN RENTA FIJA, FI"


@pytest.mark.parametrize("fund_id", ["9999-9", "abc", "../meta"])
def test_wrong_fund_link_shows_a_message(app, fund_id):
    app.run()
    app.query_params["fund"] = fund_id
    app.switch_page("app_pages/fund.py").run()
    assert not app.exception
    assert "does not exist" in app.warning[0].value


def test_api_down_shows_a_message_instead_of_a_traceback(app, monkeypatch):
    def refuse(*args, **kwargs):
        raise requests.ConnectionError

    monkeypatch.setattr(client.requests, "get", refuse)
    monkeypatch.setattr(client, "WAKE_UP_SECONDS", 0)
    app.run()
    assert not app.exception
    assert "not responding" in app.error[0].value


def test_wait_until_awake_retries_until_the_api_answers(monkeypatch):
    answers = [
        requests.ConnectionError(),
        _response(503),
        _response(200, b'{"version": "2.0.0"}'),
    ]

    def get(*args, **kwargs):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(client.requests, "get", get)
    monkeypatch.setattr(client, "RETRY_SECONDS", 0)
    assert client.wait_until_awake() == "2.0.0"
    assert answers == []


def test_a_sleeping_api_is_noticed_sooner_than_a_slow_request(monkeypatch):
    timeouts = []

    def get(url, params=None, timeout=None):
        timeouts.append(timeout)
        return _response(200, b'{"version": "2.0.0"}')

    monkeypatch.setattr(client.requests, "get", get)
    client.get_version()
    client.get_meta()
    assert timeouts == [3, 10]


def test_fund_name_opens_the_fund_of_its_row(monkeypatch):
    opened = []
    fake_st = SimpleNamespace(
        session_state={"open": SimpleNamespace(row=1)},
        switch_page=lambda page, query_params: opened.append((page, query_params)),
    )
    monkeypatch.setattr(components, "st", fake_st)
    components._open_fund("open", ["9990-0", "9994-0"])
    assert opened == [("app_pages/fund.py", {"fund": "9994-0"})]


def _open_fund_page(app, fund_id):
    app.run()
    app.query_params["fund"] = fund_id
    return app.switch_page("app_pages/fund.py").run()


def test_fund_page_shows_rating_figures_and_chart(app):
    _open_fund_page(app, "9994-0")
    assert not app.exception
    assert any(
        text.value == "★★★★★ **Top quartile of 2 Renta Fija Euro funds** · "
        "3-year Sortino better than about 99% of its peers"
        for text in app.markdown
    )
    table = app.table[0].value
    assert list(table["1 year"]) == ["+3.0%", "1.0%", "-0.5%", "n/a"]
    assert list(table["3 years"]) == ["+5.0%", "2.0%", "-2.0%", "1.90"]
    assert list(table["5 years"]) == ["+4.0%", "3.0%", "-6.0%", "1.20"]
    assert [metric.value for metric in app.metric] == ["€250.0m", "8,400"]


def test_fund_page_offers_active_classes_and_labels_quarterly_ter(app):
    _open_fund_page(app, "9990-0")
    assert not app.exception
    assert app.selectbox[0].options == ["CLASE A · EUR", "CLASE I · USD"]
    assert app.metric[-1].label == "TER Q2 2026 (CNMV)"
    assert app.metric[-1].value == "0.45%"


def test_performance_compares_the_fund_with_its_category(app):
    _open_fund_page(app, "9990-0")
    assert any(
        "**102.5**" in text.value and "Category median **106.2**" in text.value
        for text in app.markdown
    )
    assert any("2 of the 2 ranked" in text.value for text in app.caption)


def test_other_class_changes_the_chart_and_drops_the_other_lines(app):
    _open_fund_page(app, "9990-0")
    app.selectbox[0].set_value(2).run()
    assert not app.exception
    # The table still belongs to the representative class.
    assert list(app.table[0].value["3 years"]) == ["+1.0%", "3.0%", "-3.0%", "0.40"]
    assert "Rating and table: CLASE A" in [text.value for text in app.caption]
    assert not any("€STR" in text.value for text in app.markdown)
    assert not any("Category median" in text.value for text in app.markdown)
    assert any("€STR not shown" in text.value for text in app.caption)


def test_fund_without_metrics_explains_why(app):
    _open_fund_page(app, "9993-0")
    assert not app.exception
    assert "less than 3 years of history" in app.info[0].value
    assert not app.table


def test_unranked_fund_keeps_its_figures(app):
    _open_fund_page(app, "9995-0")
    assert not app.exception
    assert "is not ranked" in app.info[0].value
    assert list(app.table[0].value["5 years"]) == ["—", "—", "—", "—"]


def test_peers_tab_compares_the_fund_with_the_median(app):
    _open_fund_page(app, "9994-0")
    app.session_state["tab"] = "Peers"
    app.run()
    assert not app.exception
    captions = [text.value for text in app.caption]
    assert "This fund **5.0%** · median 3.0%" in captions
    assert "This fund **-2.0%** · median -2.5%" in captions


def test_footer_links_to_the_methodology(app):
    app.run()
    assert "docs/analytics/financial_metrics.md" in app.caption[-1].value


def test_risk_return_chart_separates_the_fund_from_its_peers():
    peer = {"display_name": "A", "cagr_3y": 0.02, "vol_3y": 0.01, "sortino_3y": 1.0}
    peers = [{**peer, "fund_id": "1-0"}, {**peer, "fund_id": "2-0", "vol_3y": 0.03}]
    spec = charts.risk_return_chart(peers, "2-0").to_dict()
    medians, _, others, own = (
        spec["datasets"][layer["data"]["name"]] for layer in spec["layer"]
    )
    assert medians == [{"volatility": 0.02, "return": 0.02}]
    assert [row["volatility"] for row in others] == [0.01]
    assert [row["volatility"] for row in own] == [0.03]


def test_chart_period_survives_a_visit_to_another_tab(app):
    _open_fund_page(app, "9990-0")
    app.segmented_control(key="period").set_value("1Y").run()
    app.session_state["tab"] = "Peers"
    app.run()
    app.session_state["tab"] = "Performance"
    app.run()
    assert not app.exception
    assert app.segmented_control(key="period").value == "1Y"


def test_sources_tab_lists_the_files_of_the_fund(app):
    _open_fund_page(app, "9990-0")
    app.session_state["tab"] = "Sources"
    app.run()
    assert not app.exception
    files = app.dataframe[0].value
    assert list(files["content"]) == ["August 2026", "July 2026", "€STR index"]
    assert list(files["sha256"]) == ["aa08", "aa07", "bbci"]


NAV = [
    {"week_end_date": "2024-08-25", "nav": 8.0},
    {"week_end_date": "2025-08-24", "nav": 10.0},
    {"week_end_date": "2025-09-07", "nav": 11.0},
    {"week_end_date": "2026-09-06", "nav": 12.0},
]
ESTR = [
    {"week_end_date": "2025-08-24", "estr_index": 200.0},
    {"week_end_date": "2026-09-06", "estr_index": 204.0},
    {"week_end_date": "2026-09-13", "estr_index": 300.0},
]


def _points(rows, series):
    return [(row["day"], row["value"]) for row in rows if row["series"] == series]


def test_growth_starts_at_100_on_the_last_week_before_the_period():
    base_day = charts.base_week(NAV, years=1)
    assert base_day == date(2025, 8, 24)
    peers = [
        {"week_end_date": "2025-08-24", "median_index": 100.0},
        {"week_end_date": "2026-09-06", "median_index": 107.0},
        {"week_end_date": "2026-09-13", "median_index": 150.0},
    ]
    rows = charts.growth_of_100(NAV, peers, ESTR, date(2026, 8, 31), base_day)
    # The last week closes after the cut-off, so it is shown on the cut-off date.
    assert _points(rows, charts.FUND) == [
        (date(2025, 8, 24), 100),
        (date(2025, 9, 7), pytest.approx(110)),
        (date(2026, 8, 31), 120),
    ]
    # The other lines end with the fund.
    assert _points(rows, charts.MEDIAN) == [
        (date(2025, 8, 24), 100),
        (date(2026, 8, 31), 107),
    ]
    assert _points(rows, charts.CASH) == [
        (date(2025, 8, 24), 100),
        (date(2026, 8, 31), 102),
    ]


@pytest.mark.parametrize("years", [5, None])
def test_growth_of_a_younger_fund_starts_with_its_history(years):
    assert charts.base_week(NAV, years) == date(2024, 8, 25)
