"""Pieces shared by several pages."""

from __future__ import annotations

from typing import Any

import streamlit as st

FUND_PAGE = "app_pages/fund.py"
CATEGORY_HELP = "CNMV investment category (*vocación inversora*), in Spanish."


def _open_fund(key: str, fund_ids: list[str]) -> None:
    row = st.session_state[key].row
    st.switch_page(FUND_PAGE, query_params={"fund": fund_ids[row]})


def fund_name_column(key: str, fund_ids: list[str]) -> Any:
    """Column where the fund name itself opens the fund.

    Not a cell selection: sorting a table selects a cell on its own, which
    would open a fund nobody clicked.
    """
    return st.column_config.ButtonColumn(
        "Fund",
        key=key,
        on_click=_open_fund,
        args=(key, fund_ids),
        type="tertiary",
        alignment="left",
    )
