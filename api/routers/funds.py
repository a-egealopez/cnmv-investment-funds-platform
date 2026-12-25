"""Fund endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query

from api import queries, schemas
from api.deps import Cursor

router = APIRouter(prefix="/funds", tags=["funds"])

FundId = Annotated[
    str,
    Path(
        pattern=queries.FUND_ID_PATTERN,
        description="CNMV registration number and compartment number.",
        examples=["4720-0"],
    ),
]


@router.get(
    "",
    response_model=schemas.FundSearch,
    summary="Search funds by name, manager or ISIN",
)
def search(
    cursor: Cursor,
    q: Annotated[
        str,
        Query(
            max_length=100,
            description="Part of a fund, manager or group name, or a full ISIN.",
            examples=["renta fija"],
        ),
    ],
    limit: Annotated[
        int,
        Query(
            ge=1,
            le=queries.SEARCH_LIMIT_MAX,
            description="Maximum number of funds to return.",
        ),
    ] = queries.SEARCH_LIMIT_DEFAULT,
) -> dict[str, object]:
    items = queries.search_funds(cursor, q, limit)
    as_of_period = queries.get_meta(cursor)["as_of_period"]
    return {"as_of_period": as_of_period, "count": len(items), "items": items}


@router.get(
    "/{fund_id}",
    response_model=schemas.Fund,
    summary="Fund header and default share class",
    responses={404: {"description": "Fund not found"}},
)
def fund(fund_id: FundId, cursor: Cursor) -> dict[str, object]:
    header = queries.get_fund(cursor, fund_id)
    if header is None:
        raise HTTPException(status_code=404, detail=f"Fund {fund_id} not found")
    as_of_period = queries.get_meta(cursor)["as_of_period"]
    return {"as_of_period": as_of_period, **header}
