"""Only door from the web app to the API: URLs, timeouts, retries and caching."""

from __future__ import annotations

import os
import time
from typing import Any
from urllib.parse import quote

import requests
import streamlit as st

API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000").rstrip("/")

TIMEOUT_SECONDS = 10
WAKE_UP_SECONDS = 120
RETRY_SECONDS = 3
# The hosting puts the API to sleep after 15 minutes without requests. Asking
# again every 10 means a sleeping API is noticed here, not halfway down a page.
VERSION_TTL_SECONDS = 600
# Data only changes with a release.
DATA_TTL_SECONDS = 3600

SEARCH_MAX_CHARS = 100
SEARCH_LIMIT = 50


class ApiError(Exception):
    """The API did not answer, or answered with an error."""


def _get(path: str, params: dict[str, str | int] | None = None) -> requests.Response:
    try:
        return requests.get(f"{API_URL}{path}", params=params, timeout=TIMEOUT_SECONDS)
    except requests.RequestException as error:
        raise ApiError(f"No answer from the API: {path}") from error


def _json(response: requests.Response) -> dict[str, Any]:
    try:
        response.raise_for_status()
        return response.json()
    except requests.RequestException as error:
        raise ApiError(f"Unexpected answer from the API: {error}") from error


@st.cache_data(ttl=VERSION_TTL_SECONDS, show_spinner=False)
def get_version() -> str:
    """Deployed API version. Fails if the API is asleep; errors are not cached."""
    return _json(_get("/health"))["version"]


def wait_until_awake() -> str:
    """Keep asking for the version until the API answers or the time runs out."""
    deadline = time.monotonic() + WAKE_UP_SECONDS
    while True:
        try:
            return get_version()
        except ApiError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(RETRY_SECONDS)


@st.cache_data(ttl=DATA_TTL_SECONDS, show_spinner=False)
def get_meta() -> dict[str, Any]:
    """Data cut-off and headline figures."""
    return _json(_get("/meta"))


@st.cache_data(ttl=DATA_TTL_SECONDS, show_spinner=False)
def get_watchlist() -> list[dict[str, Any]]:
    """Selected funds, best rank first."""
    return _json(_get("/watchlist"))["items"]


@st.cache_data(ttl=DATA_TTL_SECONDS, show_spinner=False)
def search_funds(q: str) -> list[dict[str, Any]]:
    """Funds matching a name, manager or ISIN: active first, then by size."""
    return _json(_get("/funds", {"q": q, "limit": SEARCH_LIMIT}))["items"]


@st.cache_data(ttl=DATA_TTL_SECONDS, show_spinner=False)
def get_fund(fund_id: str) -> dict[str, Any] | None:
    """Fund header, or None if the ID is unknown (404) or malformed (422)."""
    response = _get(f"/funds/{quote(fund_id, safe='')}")
    if response.status_code in (404, 422):
        return None
    return _json(response)
