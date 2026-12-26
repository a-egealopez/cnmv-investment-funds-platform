"""Fund endpoints."""

from __future__ import annotations

from datetime import date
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

ClassNumber = Annotated[
    int,
    Path(
        ge=0,
        le=2**63 - 1,  # BIGINT in Gold
        description="Number of the share class within the fund.",
        examples=[1],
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
    summary="Fund profile: header, metrics and peer position",
    responses={404: {"description": "Fund not found"}},
)
def fund(fund_id: FundId, cursor: Cursor) -> dict[str, object]:
    profile = queries.get_fund_profile(cursor, fund_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Fund {fund_id} not found")
    as_of_period = queries.get_meta(cursor)["as_of_period"]
    return {"as_of_period": as_of_period, **profile}


@router.get(
    "/{fund_id}/classes",
    response_model=schemas.ShareClassList,
    summary="Share classes of the fund",
    responses={404: {"description": "Fund not found"}},
)
def classes(fund_id: FundId, cursor: Cursor) -> dict[str, object]:
    items = queries.list_classes(cursor, fund_id)
    if items is None:
        raise HTTPException(status_code=404, detail=f"Fund {fund_id} not found")
    as_of_period = queries.get_meta(cursor)["as_of_period"]
    return {
        "as_of_period": as_of_period,
        "fund_id": fund_id,
        "count": len(items),
        "items": items,
    }


@router.get(
    "/{fund_id}/classes/{class_number}",
    response_model=schemas.ShareClassDetail,
    summary="One share class: ISIN, currency, status and expense ratio",
    responses={404: {"description": "Fund or share class not found"}},
)
def share_class(
    fund_id: FundId, class_number: ClassNumber, cursor: Cursor
) -> dict[str, object]:
    item = queries.get_class(cursor, fund_id, class_number)
    if item is None:
        raise _class_not_found(fund_id, class_number)
    as_of_period = queries.get_meta(cursor)["as_of_period"]
    return {"as_of_period": as_of_period, "fund_id": fund_id, **item}


@router.get(
    "/{fund_id}/classes/{class_number}/nav",
    response_model=schemas.ClassNav,
    summary="Weekly NAV history of one share class",
    responses={404: {"description": "Fund or share class not found"}},
)
def class_nav(
    fund_id: FundId, class_number: ClassNumber, cursor: Cursor
) -> dict[str, object]:
    items = queries.get_class_nav(cursor, fund_id, class_number)
    if items is None:
        raise _class_not_found(fund_id, class_number)
    as_of_period = queries.get_meta(cursor)["as_of_period"]
    return {
        "as_of_period": as_of_period,
        "fund_id": fund_id,
        "class_number": class_number,
        "count": len(items),
        "items": items,
    }


@router.get(
    "/{fund_id}/peers",
    response_model=schemas.FundPeers,
    summary="Ranked funds of the same category",
    responses={404: {"description": "Fund not found"}},
)
def peers(fund_id: FundId, cursor: Cursor) -> dict[str, object]:
    header = queries.get_fund(cursor, fund_id)
    items = queries.list_fund_peers(cursor, fund_id)
    if header is None or items is None:
        raise HTTPException(status_code=404, detail=f"Fund {fund_id} not found")
    as_of_period = queries.get_meta(cursor)["as_of_period"]
    return {
        "as_of_period": as_of_period,
        "fund_id": fund_id,
        "vocation": header["vocation"],
        "count": len(items),
        "items": items,
    }


@router.get(
    "/{fund_id}/peers/growth",
    response_model=schemas.PeerGrowth,
    summary="Median growth of the fund's category since a given week",
    responses={404: {"description": "Fund not found"}},
)
def peer_growth(
    fund_id: FundId,
    cursor: Cursor,
    since: Annotated[
        date,
        Query(
            description="Base week, by the Sunday that closes it, as in `/nav`.",
            examples=["2021-09-05"],
        ),
    ],
) -> dict[str, object]:
    header = queries.get_fund(cursor, fund_id)
    items = queries.get_peer_growth(cursor, fund_id, since)
    if header is None or items is None:
        raise HTTPException(status_code=404, detail=f"Fund {fund_id} not found")
    as_of_period = queries.get_meta(cursor)["as_of_period"]
    return {
        "as_of_period": as_of_period,
        "fund_id": fund_id,
        "vocation": header["vocation"],
        "since": since,
        "count": len(items),
        "items": items,
    }


@router.get(
    "/{fund_id}/sources",
    response_model=schemas.FundSources,
    summary="Official files behind the fund's data",
    responses={404: {"description": "Fund not found"}},
)
def sources(fund_id: FundId, cursor: Cursor) -> dict[str, object]:
    items = queries.list_source_files(cursor, fund_id)
    if items is None:
        raise HTTPException(status_code=404, detail=f"Fund {fund_id} not found")
    as_of_period = queries.get_meta(cursor)["as_of_period"]
    return {
        "as_of_period": as_of_period,
        "fund_id": fund_id,
        "count": len(items),
        "items": items,
    }


def _class_not_found(fund_id: str, class_number: int) -> HTTPException:
    return HTTPException(
        status_code=404, detail=f"Class {class_number} of fund {fund_id} not found"
    )
