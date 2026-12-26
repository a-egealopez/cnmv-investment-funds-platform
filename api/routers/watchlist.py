"""Watchlist endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from api import queries, schemas
from api.deps import Cursor

router = APIRouter(prefix="/watchlist", tags=["watchlist"])


@router.get(
    "",
    response_model=schemas.Watchlist,
    summary="Funds with the best 3-year Sortino within their category",
)
def watchlist(cursor: Cursor) -> dict[str, object]:
    items = queries.list_watchlist(cursor)
    as_of_period = queries.get_meta(cursor)["as_of_period"]
    return {"as_of_period": as_of_period, "count": len(items), "items": items}
