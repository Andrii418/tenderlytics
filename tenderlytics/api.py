import json
import logging
import time
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg import Connection, OperationalError
from psycopg_pool import ConnectionPool
from pydantic import BaseModel

from . import queries
from .config import DATABASE_URL, MODELS_DIR, ROOT
from .database import create_schema
from .feed import build_calendar, build_feed, feed_title
from .names import INDUSTRIES, KINDS, PROVINCES, SOURCES
from .store import current_report

PAGE = 30
FEED_SIZE = 50
FEED_CACHE = "public, max-age=3600"
MATCHES_AGE = 1800
MOST_CHOSEN = 100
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
        app.state.matches = None
        try:
            with pool.connection() as db:
                create_schema(db)
        except OperationalError as error:
            log.warning("The database is not available yet: %s", error)
        yield


app = FastAPI(title="Tenderlytics", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=5)


@app.exception_handler(OperationalError)
def database_unavailable(request: Request, error: OperationalError) -> JSONResponse:
    log.warning("The database is not available: %s", error)
    return JSONResponse({"detail": "The database is not available"}, 503)


def database(request: Request) -> Iterator[Connection]:
    with request.app.state.pool.connection() as db:
        yield db


Database = Annotated[Connection, Depends(database)]
Industry = Annotated[str | None, Query(pattern=r"^\d{2}$")]
Language = Literal["pl", "en"]
Chosen = Annotated[list[UUID], Query(alias="id", min_length=1, max_length=MOST_CHOSEN)]


class Filters(BaseModel):
    q: Annotated[str, Query(max_length=100)] = ""
    industry: Industry = None
    province: Annotated[str | None, Query(pattern=r"^PL\d{2}$")] = None
    kind: Literal["Works", "Delivery", "Services"] | None = None
    source: Literal["BZP", "TED"] | None = None
    buyer: Annotated[int | None, Query(ge=1, le=LARGEST_ID)] = None
    min_chance: Annotated[float, Query(ge=0, le=1)] = 0


class Channel(Filters):
    lang: Language = "pl"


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
        source=filters.source,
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
        "kinds": options(KINDS),
        "sources": options(SOURCES),
    }


def options(names: dict[str, dict[str, str]], counts: dict[str, int] | None = None) -> list[dict]:
    return [
        {"id": key, "name": name} | ({} if counts is None else {"tenders": counts[key]})
        for key, name in names.items()
    ]


@app.get("/api/tenders")
def tenders(db: Database, listing: Annotated[Listing, Query()]) -> dict:
    total, found = find(db, listing, listing.sort, PAGE, (listing.page - 1) * PAGE)
    return {"total": total, "page": listing.page, "pages": -(-total // PAGE), "tenders": found}


@app.get("/api/feed", response_class=Response)
def feed(request: Request, db: Database, filters: Annotated[Channel, Query()]) -> Response:
    found = find(db, filters, "newest", FEED_SIZE)[1]
    title = feed_title(
        filters.lang,
        filters.q,
        industry=filters.industry,
        province=filters.province,
        kind=filters.kind,
        source=filters.source,
    )
    return Response(
        build_feed(str(request.base_url), title, found, filters.lang),
        media_type="application/rss+xml",
        headers={"Cache-Control": FEED_CACHE},
    )


@app.get("/api/chosen")
def chosen(db: Database, ids: Chosen) -> list[dict]:
    return queries.rows(db, queries.CHOSEN, {"ids": ids})


@app.get("/api/calendar.ics", response_class=Response)
def calendar(request: Request, db: Database, ids: Chosen, lang: Language = "pl") -> Response:
    return Response(
        build_calendar(str(request.base_url), chosen(db, ids), lang),
        media_type="text/calendar",
        headers={"Cache-Control": FEED_CACHE},
    )


@app.get("/api/matches", response_class=Response)
def matches(request: Request) -> Response:
    state = request.app.state
    if state.matches is None or state.matches[0] < time.monotonic():
        with state.pool.connection() as db:
            found = queries.rows(db, queries.MATCHES)
        text = json.dumps(found, ensure_ascii=False, separators=(",", ":"))
        if not found:
            return Response(text, media_type="application/json")
        state.matches = (time.monotonic() + MATCHES_AGE, text)
    return Response(
        state.matches[1], media_type="application/json", headers={"Cache-Control": FEED_CACHE}
    )


@app.get("/api/words")
def words() -> FileResponse:
    return FileResponse(MODELS_DIR / "words.json", headers={"Cache-Control": FEED_CACHE})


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
        {"id": key, "open": open_now[key]}
        | {field: known.get(key, nothing)[field] for field in nothing}
        for key in PROVINCES
    ]


@app.get("/api/track")
def track(db: Database) -> dict:
    return queries.track_record(db)


@app.get("/api/report")
def report(db: Database) -> dict:
    return queries.rows(db, queries.COVERAGE)[0] | {"quality": current_report(db)}


if WEB_DIR.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
