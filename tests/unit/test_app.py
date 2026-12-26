"""Web app tests: the pages run against the real API over the Gold fixture."""

import sys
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


def test_fund_name_opens_the_fund_of_its_row(monkeypatch):
    opened = []
    fake_st = SimpleNamespace(
        session_state={"open": SimpleNamespace(row=1)},
        switch_page=lambda page, query_params: opened.append((page, query_params)),
    )
    monkeypatch.setattr(components, "st", fake_st)
    components._open_fund("open", ["9990-0", "9994-0"])
    assert opened == [("app_pages/fund.py", {"fund": "9994-0"})]
