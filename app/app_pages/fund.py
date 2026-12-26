"""Fund page, opened with a shareable ?fund=<registration>-<compartment> link."""

import csv
import io
from datetime import date
from statistics import median
from typing import Any

import charts
import client
import streamlit as st

PERIODS = {"1Y": 1, "3Y": 3, "5Y": 5, "Max": None}
QUARTILES = {
    1: "Top quartile",
    2: "Second quartile",
    3: "Third quartile",
    4: "Bottom quartile",
}
# Codes that dbt gives to the classes without comparable metrics.
REASONS = {
    "no_recent_nav": "it no longer publishes a NAV, usually because it was closed "
    "or merged",
    "short_history": "it has less than 3 years of history",
    "other_currency": "its currency is not the euro or is not reported",
    "gap_gt_max": "its NAV history has a gap above the accepted limit",
    "dormant": "it was dormant during part of the period",
    "extreme_return": "its NAV history has an extreme weekly return",
}
# Title, field, number format of the chart and of the text, and how to read it.
PEER_METRICS = [
    ("Sortino ratio", "sortino_3y", ".1f", "{:.2f}", "Higher is better"),
    ("Annualised return", "cagr_3y", ".0%", "{:.1%}", "Higher is better"),
    ("Annualised volatility", "vol_3y", ".0%", "{:.1%}", "Lower is less risk"),
    ("Max drawdown", "max_drawdown_3y", ".0%", "{:.1%}", "Closer to 0% is better"),
]


def percent(value: float | None, *, signed: bool = False) -> str:
    if value is None:
        return "—"
    value = round(value, 3) + 0.0  # no "-0.0%"
    return f"{value:+.1%}" if signed else f"{value:.1%}"


def ratio(value: float | None) -> str:
    return "—" if value is None else f"{value:.2f}"


def euros(value: float) -> str:
    return f"€{value / 1e9:,.1f}bn" if value >= 1e9 else f"€{value / 1e6:,.1f}m"


def day_text(day: date) -> str:
    return f"{day.day} {day:%B %Y}"


def month(period: str) -> str:
    return f"{date(int(period[:4]), int(period[4:]), 1):%B %Y}"


def why_not_compared(fund: dict[str, Any]) -> str:
    reason = REASONS.get(fund["status_reason"]) or REASONS.get(fund["status"])
    if reason is None:
        return "This fund cannot be compared with its peers."
    return f"This fund cannot be compared with its peers because {reason}."


def why_not_ranked(fund: dict[str, Any]) -> str:
    if fund["metrics"] is None:
        return why_not_compared(fund)
    if fund["metrics"]["sortino_status_3y"] != "ok":
        return (
            "This fund has no rating because its 3-year Sortino is not reliable: "
            "it has almost no downside deviation."
        )
    return (
        f"This fund has no rating: the category *{fund['vocation']}* is not ranked, "
        "because its funds are not directly comparable."
    )


def show_rating(fund: dict[str, Any]) -> None:
    peers = fund["peers"]
    if peers is None:
        st.info(why_not_ranked(fund), icon=":material/info:")
        return
    stars = peers["star_rating"]
    beaten = 100 - peers["peer_percentile"]
    with st.container(border=True, key="rating"):
        st.markdown(
            f"{'★' * stars}{'☆' * (5 - stars)} **{QUARTILES[peers['peer_quartile']]} "
            f"of {peers['n_peers']} {fund['vocation']} funds** · "
            + (
                f"3-year Sortino better than about {beaten:.0f}% of its peers"
                if beaten >= 1
                else "3-year Sortino among the lowest of its peers"
            )
        )


def show_figures(fund: dict[str, Any], share_class: dict[str, Any]) -> None:
    metrics = fund["metrics"]
    if metrics is None:
        figures = st.container()
    else:
        table, figures = st.columns(2, gap="large")
        with table:
            st.table(
                {
                    "": [
                        "Annualised return",
                        "Annualised volatility",
                        "Max drawdown",
                        "Sortino ratio",
                    ],
                    "1 year": [
                        percent(metrics["ret_1y"], signed=True),
                        percent(metrics["vol_1y"]),
                        percent(-metrics["max_drawdown_1y"]),
                        "n/a",  # too few weeks: see financial_metrics.md
                    ],
                    "3 years": [
                        percent(metrics["cagr_3y"], signed=True),
                        percent(metrics["vol_3y"]),
                        percent(-metrics["max_drawdown_3y"]),
                        ratio(metrics["sortino_3y"]),
                    ],
                    "5 years": [
                        percent(metrics["cagr_5y"], signed=True),
                        percent(metrics["vol_5y"]),
                        "—"
                        if metrics["max_drawdown_5y"] is None
                        else percent(-metrics["max_drawdown_5y"]),
                        ratio(metrics["sortino_5y"]),
                    ],
                },
                border="horizontal",
                hide_index=True,
                alt="Annualised return, volatility, max drawdown and Sortino at 1, 3 and 5 years",
            )
            if metrics["cagr_5y"] is None:
                st.caption("— : without 5 years of clean history.")
    with figures, st.container(horizontal=True):
        if metrics is not None:
            st.metric("AUM", euros(metrics["aum"]), border=True)
            st.metric("Investors", f"{metrics['participants']:,}", border=True)
        ter = share_class["total_expense_ratio_rate"]
        if ter is not None:
            day = date.fromisoformat(share_class["total_expense_ratio_date"])
            st.metric(
                f"TER Q{(day.month + 2) // 3} {day.year} (CNMV)",
                f"{ter:.2%}",
                border=True,
                width="stretch" if metrics is not None else "content",
                help="Total expense ratio published by the CNMV for that quarter "
                "only. It is not a yearly figure.",
            )


def show_performance(fund: dict[str, Any], share_class: dict[str, Any]) -> None:
    nav = client.get_class_nav(fund["fund_id"], share_class["class_number"])
    if not nav:
        st.info("This share class has no NAV history.", icon=":material/info:")
        return
    text, control = st.columns([3, 1], vertical_alignment="center")
    # Kept while another tab is open.
    period = control.segmented_control(
        "Period",
        list(PERIODS),
        default="5Y",
        required=True,
        key="period",
        label_visibility="collapsed",
        persist_state="page",
    )
    in_euros = share_class["class_currency_code"] == "EUR"
    base_day = charts.base_week(nav, PERIODS[period or "5Y"])
    # The peers are measured in euros, like the €STR.
    position = fund["peers"] if in_euros else None
    peers = (
        client.get_peer_growth(fund["fund_id"], base_day.isoformat())
        if position
        else []
    )
    rows = charts.growth_of_100(
        nav,
        peers,
        client.get_estr() if in_euros else [],
        date.fromisoformat(client.get_meta()["as_of_date"]),
        base_day,
    )
    last = {row["series"]: row["value"] for row in rows}
    summary = (
        f"NAV rebased to 100 on {day_text(rows[0]['day'])}: "
        f"**{last[charts.FUND]:.1f}** on {day_text(nav_end(rows))}"
    )
    if charts.MEDIAN in last:
        summary += f" · Category median **{last[charts.MEDIAN]:.1f}**"
    if charts.CASH in last:
        summary += f" · €STR **{last[charts.CASH]:.1f}**"
    text.markdown(summary)
    st.altair_chart(charts.growth_chart(rows), alt=summary.replace("**", ""))
    notes = []
    if peers and position:
        notes.append(
            f"Category median: {peers[0]['n_funds']} of the "
            f"{position['n_peers']} ranked *{fund['vocation']}* funds, those with "
            "a NAV since the start of the period."
        )
    notes.append(
        "Compounded €STR shown as a cash alternative, not as the fund's benchmark."
        if in_euros
        else "Category median and €STR not shown: the currency of this class is not "
        "the euro or is not reported."
    )
    st.caption(" ".join(notes))


def nav_end(rows: list[dict[str, Any]]) -> date:
    return max(row["day"] for row in rows if row["series"] == charts.FUND)


def show_peers(fund: dict[str, Any]) -> None:
    peers = client.get_peers(fund["fund_id"])
    if not peers:
        st.info(why_not_ranked(fund), icon=":material/info:")
        return
    st.markdown(
        f"Each dot is one of the {len(peers)} ranked *{fund['vocation']}* funds, over "
        "the last 3 years. The large dot is this fund and the lines are the medians."
    )
    own = next(peer for peer in peers if peer["fund_id"] == fund["fund_id"])
    st.markdown("**Risk and return** · Annualised, 3 years")
    st.altair_chart(
        charts.risk_return_chart(peers, fund["fund_id"]),
        alt=f"This fund: return {own['cagr_3y']:.1%}, volatility {own['vol_3y']:.1%}, "
        f"among {len(peers)} funds",
    )
    st.markdown(
        "**Position on each metric** · The height of the dots has no meaning: it only "
        "keeps them apart."
    )
    # Two rows of two, so that a narrow screen keeps the order.
    columns = [*st.columns(2, gap="large"), *st.columns(2, gap="large")]
    for column, (title, field, axis, text, hint) in zip(
        columns, PEER_METRICS, strict=True
    ):
        sign = -1 if field == "max_drawdown_3y" else 1
        values = [{**peer, field: sign * peer[field]} for peer in peers]
        mine = text.format(sign * own[field])
        middle = text.format(median(peer[field] for peer in values))
        with column:
            st.markdown(f"**{title}** · {hint}")
            st.altair_chart(
                charts.peer_chart(values, fund["fund_id"], field, axis),
                alt=f"{title}: this fund {mine}, median {middle}",
            )
            st.caption(f"This fund **{mine}** · median {middle}")
    st.caption(
        "Peers are the funds of the same CNMV category. Own rating, not official."
    )


def show_sources(fund: dict[str, Any], share_class: dict[str, Any]) -> None:
    files = client.get_sources(fund["fund_id"])
    st.markdown(
        "Every figure on this page comes from these official files. Each CNMV file "
        "covers all funds for one month. The SHA-256 is the fingerprint of the file "
        "we used: compute it on your copy to check that it is the same."
    )
    nav = client.get_class_nav(fund["fund_id"], share_class["class_number"])
    if nav:
        text = io.StringIO()
        writer = csv.DictWriter(text, fieldnames=["week_end_date", "nav"])
        writer.writeheader()
        writer.writerows(nav)
        st.download_button(
            "Weekly NAV (CSV)",
            text.getvalue(),
            file_name=f"{fund['fund_id']}_class_{share_class['class_number']}_nav.csv",
            mime="text/csv",
            icon=":material/download:",
            on_click="ignore",
        )
    st.dataframe(
        [
            {
                "source": file["source"].upper(),
                "content": month(file["period"]) if file["period"] else "€STR index",
                "link": file["url"],
                "sha256": file["sha256"],
                "downloaded": date.fromisoformat(file["downloaded_at"][:10]),
            }
            for file in files
        ],
        column_config={
            "source": st.column_config.TextColumn("Source", width="small"),
            "content": st.column_config.TextColumn("Content"),
            "link": st.column_config.LinkColumn(
                "Official file", display_text="Download"
            ),
            "sha256": st.column_config.TextColumn("SHA-256", width="large"),
            "downloaded": st.column_config.DateColumn(
                "Downloaded", format="D MMM YYYY"
            ),
        },
        hide_index=True,
        height=420,
        alt="Official files behind the figures of this fund",
    )


def class_label(share_class: dict[str, Any]) -> str:
    currency = share_class["class_currency_code"]
    name = share_class["class_name"]
    return name if currency == "N/D" else f"{name} · {currency}"


def choose_class(fund: dict[str, Any]) -> dict[str, Any]:
    """Selected share class: only active ones are offered."""
    classes = {c["class_number"]: c for c in client.get_classes(fund["fund_id"])}
    active = [number for number, c in classes.items() if c["is_active"]]
    default = fund["default_class_number"]
    if len(active) < 2:
        return classes[default]
    chosen = st.selectbox(
        "Share class",
        active,
        index=active.index(default),
        format_func=lambda number: class_label(classes[number]),
        key=f"class_{fund['fund_id']}",
        help=None
        if fund["metrics"] is None
        else f"The rating and the table always use {classes[default]['class_name']}, "
        "the class that represents the fund. The chart, the TER and the CSV "
        "follow your choice.",
    )
    if fund["metrics"] is not None and chosen != default:
        st.caption(f"Rating and table: {classes[default]['class_name']}")
    return classes[chosen]


def show_fund(fund: dict[str, Any]) -> None:
    name, selector = st.columns([3, 1], vertical_alignment="bottom")
    with name:
        st.title(fund["display_name"])
        if not fund["is_active"]:
            st.badge("Inactive", icon=":material/block:", color="gray")
        st.markdown(
            f"{fund['manager_name']} · {fund['vocation']} · CNMV no. {fund['fund_id']}"
        )
    with selector:
        share_class = choose_class(fund)
    show_rating(fund)
    show_figures(fund, share_class)
    # Only the open tab asks the API for its data.
    performance, peers, sources = st.tabs(
        ["Performance", "Peers", "Sources"], on_change="rerun", key="tab"
    )
    if performance.open:
        with performance:
            show_performance(fund, share_class)
    if peers.open:
        with peers:
            show_peers(fund)
    if sources.open:
        with sources:
            show_sources(fund, share_class)


st.page_link("app_pages/home.py", label="Back to search", icon=":material/arrow_back:")

fund_id = st.query_params.get("fund", "").strip()
fund = client.get_fund(fund_id) if fund_id else None

if not fund_id:
    st.info("Choose a fund from the search or the watchlist to see its profile.")
elif fund is None:
    st.warning("This fund does not exist. Check the link or search by name.")
else:
    show_fund(fund)
