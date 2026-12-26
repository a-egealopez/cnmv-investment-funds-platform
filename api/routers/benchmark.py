"""Benchmark endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from api import queries, schemas
from api.deps import Cursor

router = APIRouter(prefix="/benchmark", tags=["benchmark"])


@router.get(
    "/estr",
    response_model=schemas.EstrIndex,
    summary="Weekly compounded €STR index, the return of holding cash",
)
def estr(cursor: Cursor) -> dict[str, object]:
    items = queries.get_estr_index(cursor)
    as_of_period = queries.get_meta(cursor)["as_of_period"]
    return {"as_of_period": as_of_period, "count": len(items), "items": items}
