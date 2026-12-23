import logging
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg import Connection, OperationalError
from psycopg_pool import ConnectionPool
from pydantic import BaseModel

from . import queries
from .config import DATABASE_URL, ROOT
from .database import create_schema
from .feed import build_feed, feed_title
from .names import INDUSTRIES, KINDS, PROVINCES
from .store import current_report

PAGE = 30
FEED_SIZE = 50
FEED_CACHE = "public, max-age=3600"
LARGEST_ID = 2**31 - 1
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
Industry = Annotated[str | None, Query(pattern=r"^\d{2}$")]


class Filters(BaseModel):
    q: Annotated[str, Query(max_length=100)] = ""
    industry: Industry = None
    province: Annotated[str | None, Query(pattern=r"^PL\d{2}$")] = None
    kind: Literal["Works", "Delivery", "Services"] | None = None
    buyer: Annotated[int | None, Query(ge=1, le=LARGEST_ID)] = None
    min_chance: Annotated[float, Query(ge=0, le=1)] = 0


class Listing(Filters):
    sort: Literal["chance", "deadline", "newest"] = "newest"
    page: Annotated[int, Query(ge=1, le=1000)] = 1


def find(
    db: Connection, filters: Filters, sort: str, limit: int, offset: int = 0
) -> tuple[int, list[dict]]:
    return queries.search(
        db,
        sort,
        filters.q.replace("\0", ""),
        industry=filters.industry,
        province=filters.province,
        kind=filters.kind,
        buyer=filters.buyer,
        min_chance=filters.min_chance,
        limit=limit,
        offset=offset,
    )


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
def tenders(db: Database, listing: Annotated[Listing, Query()]) -> dict:
    total, found = find(db, listing, listing.sort, PAGE, (listing.page - 1) * PAGE)
    return {"total": total, "page": listing.page, "pages": -(-total // PAGE), "tenders": found}


@app.get("/api/feed", response_class=Response)
def feed(request: Request, db: Database, filters: Annotated[Filters, Query()]) -> Response:
    found = find(db, filters, "newest", FEED_SIZE)[1]
    title = feed_title(filters.q, filters.industry, filters.province, filters.kind)
    return Response(
        build_feed(str(request.base_url), title, found),
        media_type="application/rss+xml",
        headers={"Cache-Control": FEED_CACHE},
    )


@app.get("/api/tenders/{tender_id}")
def tender(db: Database, tender_id: UUID) -> dict:
    found = queries.details(db, str(tender_id))
    if found is None:
        raise HTTPException(404, "There is no such tender")
    return found


@app.get("/api/buyers/{buyer_id}")
def buyer(db: Database, buyer_id: Annotated[int, Path(ge=1, le=LARGEST_ID)]) -> dict:
    found = queries.buyer_profile(db, buyer_id)
    if found is None:
        raise HTTPException(404, "There is no such buyer")
    total, tenders = find(db, Filters(buyer=buyer_id), "deadline", PAGE)
    return found | {"open": total, "tenders": tenders}


@app.get("/api/map")
def country_map(db: Database, industry: Industry = None) -> list[dict]:
    known = {row["province"]: row for row in queries.rows(db, queries.PROVINCES, (industry,))}
    open_now = dict.fromkeys(PROVINCES, 0)
    for row in queries.rows(db, queries.FILTERS):
        if row["province"] in open_now and industry in (None, row["industry"]):
            open_now[row["province"]] += row["tenders"]
    nothing = {"tenders": 0, "small": None}
    return [
        {"id": key, "name": name, "open": open_now[key]}
        | {field: known.get(key, nothing)[field] for field in nothing}
        for key, name in PROVINCES.items()
    ]


@app.get("/api/track")
def track(db: Database) -> dict:
    return queries.track_record(db)


@app.get("/api/report")
def report(db: Database) -> dict:
    return queries.rows(db, queries.COVERAGE)[0] | {"quality": current_report(db)}


if WEB_DIR.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
