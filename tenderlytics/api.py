import json
import logging
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg import Connection, OperationalError
from psycopg_pool import ConnectionPool

from . import queries
from .config import DATABASE_URL, MODELS_DIR, ROOT
from .database import create_schema
from .names import INDUSTRIES, KINDS, PROVINCES

PAGE = 30
DATABASE_TIMEOUT = 15
WEB_DIR = ROOT / "web" / "dist"

log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    with ConnectionPool(
        DATABASE_URL,
        min_size=1,
        max_size=5,
        timeout=DATABASE_TIMEOUT,
        check=ConnectionPool.check_connection,
    ) as pool:
        app.state.pool = pool
        try:
            with pool.connection() as db:
                create_schema(db)
        except OperationalError as error:
            log.warning("The database is not available yet: %s", error)
        yield


app = FastAPI(title="Tenderlytics", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1000)


@app.exception_handler(OperationalError)
def database_unavailable(request: Request, error: OperationalError) -> JSONResponse:
    log.warning("The database is not available: %s", error)
    return JSONResponse({"detail": "The database is not available"}, 503)


def database(request: Request) -> Iterator[Connection]:
    with request.app.state.pool.connection() as db:
        yield db


Database = Annotated[Connection, Depends(database)]


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/filters")
def filters(db: Database) -> dict:
    industries, provinces = dict.fromkeys(INDUSTRIES, 0), dict.fromkeys(PROVINCES, 0)
    for row in queries.rows(db, queries.FILTERS):
        if row["industry"] in industries:
            industries[row["industry"]] += row["tenders"]
        if row["province"] in provinces:
            provinces[row["province"]] += row["tenders"]
    return {
        "industries": options(INDUSTRIES, industries),
        "provinces": options(PROVINCES, provinces),
        "kinds": [{"id": key, "name": name} for key, name in KINDS.items()],
    }


def options(names: dict[str, str], counts: dict[str, int]) -> list[dict]:
    found = [
        {"id": key, "name": names[key], "tenders": count} for key, count in counts.items() if count
    ]
    return sorted(found, key=lambda option: option["name"])


@app.get("/api/tenders")
def tenders(
    db: Database,
    q: Annotated[str, Query(max_length=100)] = "",
    industry: Annotated[str | None, Query(pattern=r"^\d{2}$")] = None,
    province: Annotated[str | None, Query(pattern=r"^PL\d{2}$")] = None,
    kind: Literal["Works", "Delivery", "Services"] | None = None,
    min_chance: Annotated[float, Query(ge=0, le=1)] = 0,
    sort: Literal["chance", "deadline", "newest"] = "newest",
    page: Annotated[int, Query(ge=1, le=1000)] = 1,
) -> dict:
    total, found = queries.search(
        db,
        sort,
        q.replace("\0", ""),
        industry=industry,
        province=province,
        kind=kind,
        min_chance=min_chance,
        limit=PAGE,
        offset=(page - 1) * PAGE,
    )
    return {"total": total, "page": page, "pages": -(-total // PAGE), "tenders": found}


@app.get("/api/tenders/{tender_id}")
def tender(db: Database, tender_id: UUID) -> dict:
    found = queries.details(db, str(tender_id))
    if found is None:
        raise HTTPException(404, "There is no such tender")
    return found


@app.get("/api/report")
def report(db: Database) -> dict:
    path = MODELS_DIR / "report.json"
    quality = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    return queries.rows(db, queries.COVERAGE)[0] | {"quality": quality}


if WEB_DIR.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
