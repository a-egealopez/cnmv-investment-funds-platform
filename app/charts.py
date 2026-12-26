"""Charts of the fund page, and the calculations that only serve to draw them."""

from __future__ import annotations

from datetime import date
from statistics import median
from typing import Any

import altair as alt
import pandas as pd

# Checked for colour-blind readers and for contrast on the page background.
FUND_COLOR = "#4338CA"
MEDIAN_COLOR = "#B45309"
CASH_COLOR = "#0F9488"
PEER_COLOR = "#74748F"
TEXT_COLOR = "#1B1F24"

FUND = "This fund"
MEDIAN = "Category median"
CASH = "€STR"


def _years_before(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # 29 February
        return day.replace(year=day.year - years, day=28)


def base_week(nav: list[dict[str, Any]], years: int | None) -> date:
    """Week that is worth 100: the last one on or before the start of the period.

    A younger fund starts with its first week. years=None takes the whole history.
    """
    weeks = [date.fromisoformat(point["week_end_date"]) for point in nav]
    if years is None:
        return weeks[0]
    start = _years_before(weeks[-1], years)
    return max((week for week in weeks if week <= start), default=weeks[0])


def growth_of_100(
    nav: list[dict[str, Any]],
    peers: list[dict[str, Any]],
    estr: list[dict[str, Any]],
    as_of: date,
    base_day: date,
) -> list[dict[str, Any]]:
    """Fund, category median and €STR on a base of 100 in the base week.

    The median already comes from the API on that base.
    """
    weeks = {date.fromisoformat(p["week_end_date"]): p["nav"] for p in nav}
    last_day = max(weeks)
    rows = [
        {"series": FUND, "day": day, "value": 100 * value / weeks[base_day]}
        for day, value in weeks.items()
        if day >= base_day
    ]
    medians = {date.fromisoformat(p["week_end_date"]): p["median_index"] for p in peers}
    rows += [
        {"series": MEDIAN, "day": day, "value": value}
        for day, value in medians.items()
        if day <= last_day
    ]
    index = {date.fromisoformat(p["week_end_date"]): p["estr_index"] for p in estr}
    if base_day in index:
        rows += [
            {"series": CASH, "day": day, "value": 100 * value / index[base_day]}
            for day, value in index.items()
            if base_day <= day <= last_day
        ]
    # The last week is dated on its Sunday, which can fall after the cut-off.
    return [{**row, "day": min(row["day"], as_of)} for row in rows]


def growth_chart(rows: list[dict[str, Any]]) -> alt.LayerChart | alt.FacetChart:
    """One line per series, named at its end, with a shared tooltip."""
    frame = pd.DataFrame(rows)
    frame["day"] = pd.to_datetime(frame["day"])
    names = [name for name in (FUND, MEDIAN, CASH) if name in set(frame["series"])]
    wide = frame.pivot(index="day", columns="series", values="value").reset_index()
    color = alt.Color(
        "series:N",
        scale=alt.Scale(
            domain=[FUND, MEDIAN, CASH], range=[FUND_COLOR, MEDIAN_COLOR, CASH_COLOR]
        ),
        legend=alt.Legend(title=None, orient="top", values=names),
    )
    x = alt.X("day:T", title=None)
    lines = (
        alt.Chart(frame)
        .mark_line(strokeWidth=2)
        .encode(
            x=x,
            y=alt.Y("value:Q", title="Base 100", scale=alt.Scale(zero=False)),
            color=color,
        )
    )
    nearest = alt.selection_point(
        nearest=True, on="pointerover", fields=["day"], empty=False
    )
    crosshair = (
        alt.Chart(wide)
        .mark_rule(color=PEER_COLOR)
        .encode(
            x=x,
            opacity=alt.when(nearest).then(alt.value(1)).otherwise(alt.value(0)),
            tooltip=[
                alt.Tooltip("day:T", title="Week to", format="%d %b %Y"),
                *(alt.Tooltip(f"{name}:Q", format=".1f") for name in names),
            ],
        )
        .add_params(nearest)
    )
    return alt.layer(lines, crosshair).properties(height=340)


def peer_chart(
    peers: list[dict[str, Any]], fund_id: str, field: str, number_format: str
) -> alt.LayerChart | alt.FacetChart:
    """One dot per peer along the metric, with this fund and the median marked.

    The vertical position only spreads the dots so that they do not overlap.
    """
    frame = pd.DataFrame(
        {
            "name": peer["display_name"],
            "value": peer[field],
            "spread": 5 if peer["fund_id"] == fund_id else index * 7 % 11,
            "is_fund": peer["fund_id"] == fund_id,
        }
        for index, peer in enumerate(peers)
    )
    x = alt.X("value:Q", title=None, axis=alt.Axis(format=number_format, tickCount=5))
    y = alt.Y("spread:Q", axis=None, scale=alt.Scale(domain=[-2, 12]))
    tooltip = [
        alt.Tooltip("name:N", title="Fund"),
        alt.Tooltip("value:Q", title="Value", format=number_format),
    ]
    middle = pd.DataFrame({"value": [median(frame["value"])]})
    return alt.layer(
        alt.Chart(frame.loc[~frame["is_fund"]])
        .mark_circle(size=45, color=PEER_COLOR, opacity=0.45)
        .encode(x=x, y=y, tooltip=tooltip),
        alt.Chart(middle)
        .mark_rule(color=TEXT_COLOR, strokeWidth=1.5)
        .encode(
            x=x, tooltip=alt.Tooltip("value:Q", title="Median", format=number_format)
        ),
        alt.Chart(frame.loc[frame["is_fund"]])
        .mark_circle(
            size=220, color=FUND_COLOR, opacity=1, stroke="white", strokeWidth=2
        )
        .encode(x=x, y=y, tooltip=tooltip),
    ).properties(height=120, padding={"left": 5, "right": 20, "top": 5, "bottom": 5})


def risk_return_chart(
    peers: list[dict[str, Any]], fund_id: str
) -> alt.LayerChart | alt.FacetChart:
    """Volatility against return of every peer, with this fund and the medians."""
    frame = pd.DataFrame(
        {
            "name": peer["display_name"],
            "volatility": peer["vol_3y"],
            "return": peer["cagr_3y"],
            "sortino": peer["sortino_3y"],
            "is_fund": peer["fund_id"] == fund_id,
        }
        for peer in peers
    )
    x = alt.X(
        "volatility:Q", title="Volatility", axis=alt.Axis(format=".0%", tickCount=8)
    )
    y = alt.Y("return:Q", title="Return", axis=alt.Axis(format=".0%", tickCount=5))
    tooltip = [
        alt.Tooltip("name:N", title="Fund"),
        alt.Tooltip("return:Q", title="Return", format=".1%"),
        alt.Tooltip("volatility:Q", title="Volatility", format=".1%"),
        alt.Tooltip("sortino:Q", title="Sortino ratio", format=".2f"),
    ]
    middle = pd.DataFrame(
        {
            "volatility": [median(frame["volatility"])],
            "return": [median(frame["return"])],
        }
    )
    lines = alt.Chart(middle).mark_rule(color=TEXT_COLOR, strokeWidth=1)
    return alt.layer(
        lines.encode(x=x),
        lines.encode(y=y),
        alt.Chart(frame.loc[~frame["is_fund"]])
        .mark_circle(size=60, color=PEER_COLOR, opacity=0.5)
        .encode(x=x, y=y, tooltip=tooltip),
        alt.Chart(frame.loc[frame["is_fund"]])
        .mark_circle(
            size=220, color=FUND_COLOR, opacity=1, stroke="white", strokeWidth=2
        )
        .encode(x=x, y=y, tooltip=tooltip),
    ).properties(height=340)
