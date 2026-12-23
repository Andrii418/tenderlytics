from collections.abc import Iterable
from datetime import date

import psycopg

from .config import DATABASE_URL
from .parsing import Result, Tender, TenderPart

SCHEMA = """
CREATE TABLE IF NOT EXISTS tenders (
    id uuid PRIMARY KEY,
    notice_id uuid NOT NULL,
    number text NOT NULL,
    title text NOT NULL,
    kind text NOT NULL,
    procedure text,
    cpv text,
    buyer_id integer,
    buyer text NOT NULL,
    buyer_sector text,
    city text,
    province text,
    published timestamptz NOT NULL,
    deadline timestamptz,
    parts smallint NOT NULL,
    eu_funded boolean,
    deposit boolean,
    security boolean,
    conditions boolean
);
CREATE INDEX IF NOT EXISTS tenders_deadline ON tenders (deadline);
CREATE INDEX IF NOT EXISTS tenders_buyer ON tenders (buyer_id, published);

CREATE TABLE IF NOT EXISTS tender_parts (
    tender_id uuid NOT NULL REFERENCES tenders ON DELETE CASCADE,
    part smallint NOT NULL,
    description text,
    cpv text,
    value double precision,
    duration smallint,
    price_weight real,
    PRIMARY KEY (tender_id, part)
);
CREATE INDEX IF NOT EXISTS tender_parts_cpv ON tender_parts (cpv text_pattern_ops);

CREATE TABLE IF NOT EXISTS results (
    tender_id uuid NOT NULL,
    part smallint NOT NULL,
    published timestamptz NOT NULL,
    kind text NOT NULL,
    cpv text,
    buyer_id integer,
    province text,
    cancelled boolean NOT NULL,
    cancel_reason smallint,
    offers smallint,
    small_company_offers smallint,
    rejected_offers smallint,
    value double precision,
    lowest double precision,
    highest double precision,
    winning double precision,
    PRIMARY KEY (tender_id, part)
);
CREATE INDEX IF NOT EXISTS results_cpv ON results (cpv text_pattern_ops, province);
CREATE INDEX IF NOT EXISTS results_published ON results (published);
CREATE INDEX IF NOT EXISTS results_buyer ON results (buyer_id);

CREATE TABLE IF NOT EXISTS forecasts (
    tender_id uuid NOT NULL,
    part smallint NOT NULL,
    small real NOT NULL,
    medium real NOT NULL,
    large real NOT NULL,
    made timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tender_id, part)
);
ALTER TABLE forecasts ADD COLUMN IF NOT EXISTS made timestamptz NOT NULL DEFAULT now();
ALTER TABLE forecasts DROP CONSTRAINT IF EXISTS forecasts_tender_id_fkey;

CREATE TABLE IF NOT EXISTS models (
    created timestamptz PRIMARY KEY,
    file bytea NOT NULL,
    report jsonb NOT NULL
);

CREATE MATERIALIZED VIEW IF NOT EXISTS market AS
SELECT industry, province, count(small) AS tenders, sum(small)::float8 AS small,
       count(*) AS finished, sum(cancelled)::float8 AS cancelled
FROM (SELECT coalesce(left(cpv, 2), '') AS industry, province,
             avg((offers <= 2)::int) AS small, avg(cancelled::int) AS cancelled
      FROM results
      GROUP BY GROUPING SETS ((coalesce(left(cpv, 2), ''), province, tender_id),
                              (province, tender_id))) AS tenders
GROUP BY industry, province;

CREATE TABLE IF NOT EXISTS downloads (
    notice_type text NOT NULL,
    day date NOT NULL,
    notices integer NOT NULL,
    PRIMARY KEY (notice_type, day)
);
"""


def connect() -> psycopg.Connection:
    return psycopg.connect(DATABASE_URL)


def create_schema(db: psycopg.Connection) -> None:
    db.execute(SCHEMA)
    db.commit()


def refresh_market(db: psycopg.Connection) -> None:
    db.execute("REFRESH MATERIALIZED VIEW market")
    db.commit()


def insert(db: psycopg.Connection, table: str, rows: Iterable[tuple], conflict: str) -> None:
    rows = list(rows)
    if not rows:
        return
    columns = rows[0]._fields
    with db.cursor() as cursor:
        cursor.executemany(
            f"INSERT INTO {table} ({', '.join(columns)}) "
            f"VALUES ({', '.join(['%s'] * len(columns))}) ON CONFLICT {conflict}",
            rows,
        )


def save_tenders(db: psycopg.Connection, tenders: list[Tender], parts: list[TenderPart]) -> None:
    insert(db, "tenders", tenders, "(id) DO NOTHING")
    insert(db, "tender_parts", parts, "(tender_id, part) DO NOTHING")


def save_results(db: psycopg.Connection, results: list[Result]) -> None:
    changed = [name for name in Result._fields if name not in ("tender_id", "part")]
    updates = ", ".join(f"{name} = excluded.{name}" for name in changed)
    insert(
        db,
        "results",
        results,
        f"(tender_id, part) DO UPDATE SET {updates} WHERE excluded.published > results.published",
    )


def finished_days(db: psycopg.Connection) -> set[tuple[str, date]]:
    return set(db.execute("SELECT notice_type, day FROM downloads").fetchall())


def mark_finished(db: psycopg.Connection, notice_type: str, day: date, notices: int) -> None:
    db.execute(
        "INSERT INTO downloads VALUES (%s, %s, %s) "
        "ON CONFLICT (notice_type, day) DO UPDATE SET notices = excluded.notices",
        (notice_type, day, notices),
    )
