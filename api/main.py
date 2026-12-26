"""FastAPI application: metadata, database lifecycle and health check."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from api import __version__, queries, schemas
from api.deps import Cursor
from api.routers import benchmark, funds, watchlist
from config import EXPORTS_DIR

GOLD_EXPORT_DIR = EXPORTS_DIR / "gold_bi"
# Set when the image is built; "dev" marks a run from the working copy.
APP_COMMIT = os.environ.get("APP_COMMIT", "dev")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Open Gold once at startup and close it at shutdown."""
    con = queries.connect(GOLD_EXPORT_DIR)
    try:
        # Fail at startup if Gold is missing or incomplete.
        queries.get_meta(con)
        queries.get_build_status(con)
        app.state.con = con
        yield
    finally:
        con.close()


app = FastAPI(
    title="CNMV Investment Funds API",
    summary="Read-only API over official CNMV investment fund data.",
    description="Analytical signals built from public data, not investment advice.",
    version=__version__,
    lifespan=lifespan,
)
app.include_router(funds.router)
app.include_router(watchlist.router)
app.include_router(benchmark.router)


@app.get(
    "/health",
    response_model=schemas.Health,
    tags=["meta"],
    summary="Liveness check and deployed version",
)
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__, "commit": APP_COMMIT}


@app.get(
    "/meta",
    response_model=schemas.Meta,
    tags=["meta"],
    summary="Data cut-off, build time and headline figures",
)
def meta(cursor: Cursor) -> queries.RunMeta:
    return queries.get_meta(cursor)


@app.get(
    "/pipeline",
    response_model=schemas.BuildStatus,
    tags=["meta"],
    summary="Last build: date, data cut-off and data test results",
)
def pipeline(cursor: Cursor) -> queries.BuildStatus:
    return queries.get_build_status(cursor)
