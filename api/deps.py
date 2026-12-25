"""Dependencies shared by the API endpoints."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated

import duckdb
from fastapi import Depends, Request


def get_cursor(request: Request) -> Iterator[duckdb.DuckDBPyConnection]:
    """One cursor per request: a DuckDB connection is not safe to
    share across threads."""
    cursor = request.app.state.con.cursor()
    try:
        yield cursor
    finally:
        cursor.close()


Cursor = Annotated[duckdb.DuckDBPyConnection, Depends(get_cursor)]
