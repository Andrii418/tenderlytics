from collections.abc import Iterable
from datetime import date

import psycopg
from psycopg.types.json import Jsonb

from .config import DATABASE_URL
from .parsing import Buyer, Change, Result, Tender, TenderPart, Terms

OWN_BUYER_IDS = 1_000_000_000
KEEP_DAYS = 730
DATES = {
    "tenders": "published",
    "results": "published",
    "changes": "published",
    "forecasts": "made",
    "downloads": "day",
}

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
    conditions boolean,
    source text NOT NULL DEFAULT 'BZP',
    first_deadline timestamptz,
    required_amount double precision
);
ALTER TABLE tenders ADD COLUMN IF NOT EXISTS required_amount double precision;
ALTER TABLE tenders ADD COLUMN IF NOT EXISTS source text NOT NULL DEFAULT 'BZP';
ALTER TABLE tenders ADD COLUMN IF NOT EXISTS first_deadline timestamptz;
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
    deposit double precision,
    PRIMARY KEY (tender_id, part)
);
ALTER TABLE tender_parts ADD COLUMN IF NOT EXISTS deposit double precision;
DROP INDEX IF EXISTS tender_parts_cpv;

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

CREATE TABLE IF NOT EXISTS reasons (
    tender_id uuid PRIMARY KEY,
    reasons jsonb NOT NULL
);

CREATE TABLE IF NOT EXISTS prices (
    tender_id uuid NOT NULL,
    part smallint NOT NULL,
    low double precision NOT NULL,
    middle double precision NOT NULL,
    high double precision NOT NULL,
    PRIMARY KEY (tender_id, part)
);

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

CREATE TABLE IF NOT EXISTS buyers (
    id integer PRIMARY KEY,
    national_id text NOT NULL,
    name text NOT NULL
);

CREATE TABLE IF NOT EXISTS changes (
    tender_id uuid NOT NULL,
    published timestamptz NOT NULL,
    deadline timestamptz,
    PRIMARY KEY (tender_id, published)
);

DO $$ BEGIN
IF to_regclass('terms') IS NULL THEN
    CREATE TABLE terms (
        tender_id uuid PRIMARY KEY,
        conditions jsonb NOT NULL,
        criteria jsonb NOT NULL
    );
    DELETE FROM downloads WHERE notice_type = 'ContractNotice' AND day > current_date - 60;
END IF;
END $$;
"""

MOVE_DEADLINES = """
UPDATE tenders t SET deadline = latest.deadline
FROM (SELECT DISTINCT ON (tender_id) tender_id, deadline FROM changes
      WHERE deadline IS NOT NULL ORDER BY tender_id, published DESC) AS latest
WHERE latest.tender_id = t.id AND t.deadline <> latest.deadline
"""

KNOWN_BUYERS = f"""
WITH known AS (
    SELECT id, lower(name) AS name, count(*) OVER (PARTITION BY national_id) AS ids,
           {OWN_BUYER_IDS} + (national_id::numeric % {OWN_BUYER_IDS})::int AS own_id
    FROM buyers
)
"""
JOIN_BUYERS = (
    KNOWN_BUYERS
    + """
UPDATE results r SET buyer_id = known.id FROM known
WHERE r.buyer_id = known.own_id AND known.ids = 1
""",
    KNOWN_BUYERS
    + """, joined AS (
    UPDATE tenders t SET buyer_id = known.id FROM known
    WHERE t.buyer_id = known.own_id AND (known.ids = 1 OR lower(t.buyer) = known.name)
    RETURNING t.id, t.buyer_id
)
UPDATE results r SET buyer_id = joined.buyer_id FROM joined
WHERE r.tender_id = joined.id AND r.buyer_id <> joined.buyer_id
""",
)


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
    insert(
        db,
        "tenders",
        tenders,
        "(id) DO UPDATE SET published = least(tenders.published, excluded.published), "
        "first_deadline = CASE WHEN excluded.published < tenders.published "
        "THEN excluded.first_deadline "
        "ELSE coalesce(tenders.first_deadline, excluded.first_deadline) END, "
        "required_amount = coalesce(tenders.required_amount, excluded.required_amount)",
    )
    insert(
        db,
        "tender_parts",
        parts,
        "(tender_id, part) DO UPDATE SET deposit = coalesce(tender_parts.deposit, "
        "excluded.deposit), value = coalesce(tender_parts.value, excluded.value) "
        "WHERE tender_parts.deposit IS NULL AND excluded.deposit IS NOT NULL "
        "OR tender_parts.value IS NULL AND excluded.value IS NOT NULL",
    )


def save_terms(db: psycopg.Connection, terms: list[Terms]) -> None:
    rows = [
        item._replace(conditions=Jsonb(item.conditions), criteria=Jsonb(item.criteria))
        for item in terms
        if item.conditions or item.criteria
    ]
    insert(db, "terms", rows, "(tender_id) DO NOTHING")


def save_changes(db: psycopg.Connection, changes: list[Change]) -> None:
    insert(db, "changes", changes, "(tender_id, published) DO NOTHING")


def save_buyers(db: psycopg.Connection, buyers: list[Buyer]) -> None:
    insert(
        db,
        "buyers",
        {buyer.id: buyer for buyer in buyers}.values(),
        "(id) DO UPDATE SET national_id = excluded.national_id, name = excluded.name",
    )


def move_deadlines(db: psycopg.Connection) -> None:
    db.execute(MOVE_DEADLINES)
    db.commit()


def join_buyers(db: psycopg.Connection) -> None:
    for query in JOIN_BUYERS:
        db.execute(query)
    db.commit()


def forget_old(db: psycopg.Connection) -> None:
    for table in ("terms", "reasons", "prices"):
        db.execute(
            f"DELETE FROM {table} USING tenders t WHERE t.id = tender_id AND t.deadline < now()"
        )
    for table, column in DATES.items():
        db.execute(f"DELETE FROM {table} WHERE {column} < current_date - {KEEP_DAYS}")
    db.commit()


class BuyerBook:
    def __init__(self, buyers: Iterable[tuple[int, str, str]]) -> None:
        self.known: dict[str, dict[str, int]] = {}
        self.add(buyers)

    def add(self, buyers: Iterable[tuple[int, str, str]]) -> None:
        for buyer, national, name in buyers:
            self.known.setdefault(national, {})[name.casefold()] = buyer

    def find(self, national: str | None, name: str) -> int | None:
        if national is None:
            return None
        names = self.known.get(national, {})
        buyers = set(names.values())
        if len(buyers) == 1:
            return buyers.pop()
        return names.get(name.casefold(), OWN_BUYER_IDS + int(national) % OWN_BUYER_IDS)


def read_buyers(db: psycopg.Connection) -> BuyerBook:
    return BuyerBook(db.execute("SELECT id, national_id, name FROM buyers"))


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
