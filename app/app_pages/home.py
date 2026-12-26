"""Landing page: fund search, headline figures, examples and watchlist."""

from datetime import date, datetime
from typing import Any

import client
import components
import streamlit as st

# Real funds of three categories, for visitors who do not know any name.
EXAMPLES = {
    "4841-0": "Magallanes European Equity",
    "4253-0": "Santander Gestión Global Equilibrado",
    "3932-0": "Ibercaja Ahorro Renta Fija",
}


def search_group() -> None:
    st.session_state.q = st.session_state.open_group.label


def build_summary(status: dict[str, Any]) -> str:
    built = datetime.fromisoformat(status["built_at"])
    period = status["as_of_period"]
    cutoff = date(int(period[:4]), int(period[4:]), 1)
    text = f"Last build {built.day} {built:%B %Y} · Data cut-off {cutoff:%B %Y}"
    if status["tests_total"] is None:
        return text
    text += (
        f" · {status['tests_passed']} of {status['tests_total']} data quality tests "
        "passed"
    )
    warned = status["tests_warned"]
    if warned:
        text += f", {warned} {'warning' if warned == 1 else 'warnings'}"
    return text


st.title("Search and compare Spanish investment funds")

query = st.text_input(
    "Search by fund name, manager or ISIN",
    max_chars=client.SEARCH_MAX_CHARS,
    key="q",
    type="search",
    placeholder="For example: magallanes",
    bind="query-params",
).strip()

if query:
    funds = client.search_funds(query)
    if not funds:
        st.info("No funds match your search. Try part of the name or a full ISIN.")
    else:
        if len(funds) == client.SEARCH_LIMIT:
            st.caption(
                f"Showing the first {client.SEARCH_LIMIT} funds. "
                "Add another word to narrow the search."
            )
        st.caption(
            "Click a fund to open it, or a management group to search its funds."
        )
        st.dataframe(
            [
                {
                    "fund": fund["display_name"],
                    "group": fund["manager_group_name"],
                    "category": fund["vocation"],
                    "peers": "Yes" if fund["is_in_panorama"] else "No",
                    "status": ["Active" if fund["is_active"] else "Inactive"],
                }
                for fund in funds
            ],
            column_config={
                "fund": components.fund_name_column(
                    "open_search", [fund["fund_id"] for fund in funds]
                ),
                "group": st.column_config.ButtonColumn(
                    "Management group",
                    key="open_group",
                    on_click=search_group,
                    type="tertiary",
                    alignment="left",
                ),
                "category": st.column_config.TextColumn(
                    "Category", help=components.CATEGORY_HELP
                ),
                "peers": st.column_config.TextColumn(
                    "Peer comparison",
                    help="Whether the fund has enough clean history (3 years) "
                    "to be compared with its category.",
                ),
                "status": st.column_config.MultiselectColumn(
                    "Status", options=["Active", "Inactive"], color=["green", "gray"]
                ),
            },
            hide_index=True,
            height="content",
            alt="Funds that match the search",
        )
else:
    meta = client.get_meta()
    with st.container(horizontal=True):
        st.metric(
            "Assets under management",
            f"€{meta['total_aum_managed'] / 1e9:,.0f}bn",
            border=True,
        )
        st.metric("Active funds", f"{meta['n_funds_active']:,}", border=True)
        st.metric(
            "Management groups", f"{meta['n_manager_groups_active']:,}", border=True
        )
        st.metric("Months of history", f"{meta['n_months']:,}", border=True)
    st.caption(build_summary(client.get_build_status()))

    with st.container(horizontal=True, vertical_alignment="center"):
        st.markdown("**Not sure where to start?**", width="content")
        for fund_id, name in EXAMPLES.items():
            st.page_link(
                components.FUND_PAGE,
                label=name,
                icon=":material/arrow_forward:",
                query_params={"fund": fund_id},
            )

    st.header("Watchlist")
    st.markdown(
        "The two funds with the best 3-year Sortino in each of ten categories, ranked "
        "by position within their category. Fund size and popularity play no part. "
        "Past performance, not a recommendation. Click a fund to open it."
    )
    watchlist = client.get_watchlist()
    st.dataframe(
        [
            {
                "rank": item["rnk"],
                "fund": item["display_name"],
                "category": item["vocation"],
                "return": item["cagr_3y"],
                "drawdown": -item["max_drawdown_3y"],
                "sortino": item["sortino_3y"],
            }
            for item in watchlist
        ],
        column_config={
            "rank": st.column_config.NumberColumn("Rank", width="small"),
            "fund": components.fund_name_column(
                "open_watchlist", [item["fund_id"] for item in watchlist]
            ),
            "category": st.column_config.TextColumn(
                "Category", help=components.CATEGORY_HELP
            ),
            "return": st.column_config.NumberColumn(
                "3y annualised return",
                format="percent",
            ),
            "drawdown": st.column_config.NumberColumn(
                "3y max drawdown",
                format="percent",
            ),
            "sortino": st.column_config.NumberColumn(
                "3y Sortino ratio",
                format="%.2f",
                help="Risk-free rate: €STR. Not comparable between categories, so the column is not in "
                "order.",
            ),
        },
        hide_index=True,
        height="content",
        alt="Watchlist: funds with the best 3-year Sortino in their category",
    )
