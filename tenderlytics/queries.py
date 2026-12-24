import re

from psycopg import Connection
from psycopg.rows import dict_row

ENOUGH_TENDERS = 30
CPV_LENGTHS = (5, 3, 2)
SORTS = {
    "chance": "c.chance DESC, t.deadline",
    "deadline": "t.deadline, c.chance DESC",
    "newest": "t.published DESC",
}

ROW = """
t.id::text, t.title, t.buyer, t.city, t.province, t.kind, left(t.cpv, 2) AS industry,
t.published, t.deadline, nullif(t.first_deadline, t.deadline) AS first_deadline, t.parts,
t.source, c.chance
"""

OPEN = """
WITH c AS (
    SELECT f.tender_id, avg(f.small) AS chance
    FROM forecasts f JOIN tenders t ON t.id = f.tender_id
    LEFT JOIN results r ON r.tender_id = f.tender_id AND r.part = f.part
    WHERE t.deadline > now() AND r.tender_id IS NULL
    GROUP BY f.tender_id
)
"""

SEARCH = (
    OPEN
    + f"SELECT {ROW}, count(*) OVER () AS total"
    + """
FROM tenders t JOIN c ON c.tender_id = t.id
CROSS JOIN LATERAL (
    SELECT regexp_replace(lower(concat_ws(' ', '', t.title, t.buyer, t.city)
                          COLLATE "pg_c_utf8"),
                          '[^[:alnum:]]+', ' ', 'g') AS words
) AS s
WHERE (%(industry)s::text IS NULL OR left(t.cpv, 2) = %(industry)s)
  AND (%(province)s::text IS NULL OR t.province = %(province)s)
  AND (%(kind)s::text IS NULL OR t.kind = %(kind)s)
  AND (%(source)s::text IS NULL OR t.source = %(source)s)
  AND (%(buyer)s::int IS NULL OR t.buyer_id = %(buyer)s)
  AND c.chance >= %(min_chance)s
  AND (%(words)s::text[] IS NULL OR concat(s.words,
       translate(s.words, 'ąćęłńóśźż', 'acelnoszz')) LIKE ALL (%(words)s))
ORDER BY {order}, t.id
LIMIT %(limit)s OFFSET %(offset)s
"""
)

CHOSEN = f"""
SELECT {ROW}
FROM tenders t LEFT JOIN LATERAL (
    SELECT avg(small) AS chance FROM forecasts WHERE tender_id = t.id
) AS c ON true
WHERE t.id = ANY (%(ids)s::uuid[]) ORDER BY array_position(%(ids)s::uuid[], t.id)
"""

MATCHES = (
    OPEN
    + """
SELECT t.id::text, left(t.title, 160) AS title, t.city, t.cpv, t.province, t.kind, t.source,
       round(c.chance::numeric, 3)::float8 AS chance
FROM tenders t JOIN c ON c.tender_id = t.id WHERE t.cpv IS NOT NULL
"""
)

TENDER = """
SELECT id::text, notice_id::text, number, title, buyer, city, province, kind, cpv, buyer_id,
       left(cpv, 2) AS industry, published, deadline, parts, eu_funded, deposit, security,
       nullif(first_deadline, deadline) AS first_deadline, source, terms.conditions,
       terms.criteria, reasons.reasons,
       (SELECT array_agg(published ORDER BY published DESC) FROM changes WHERE tender_id = id)
       AS changed
FROM tenders LEFT JOIN terms ON terms.tender_id = id LEFT JOIN reasons ON reasons.tender_id = id
WHERE id = %s
"""

PARTS = """
SELECT p.part, p.description, p.duration, p.price_weight, p.deposit, f.small AS chance,
       r.offers, r.cancelled, r.winning, s.low, s.middle, s.high
FROM tender_parts p LEFT JOIN forecasts f USING (tender_id, part)
LEFT JOIN results r USING (tender_id, part) LEFT JOIN prices s USING (tender_id, part)
WHERE p.tender_id = %s ORDER BY p.part
"""

OFFERS = """
WITH alike AS (
    SELECT *, 1::float8 / count(*) OVER (PARTITION BY tender_id) AS weight
    FROM results
    WHERE {where} AND offers IS NOT NULL
), sums AS (
    SELECT count(DISTINCT tender_id) AS tenders, sum(weight) AS weight FROM alike
)
SELECT (SELECT tenders FROM sums) AS tenders,
       (SELECT array_agg(coalesce(share, 0) ORDER BY n)
        FROM generate_series(0, 6) AS n
        LEFT JOIN (SELECT least(offers, 6) AS offers, sum(weight) / (SELECT weight FROM sums)
                   AS share FROM alike GROUP BY 1) AS counted ON counted.offers = n) AS shares,
       (SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY highest / lowest)
        FROM alike WHERE offers > 1 AND lowest > 0 AND highest >= lowest) AS price_gap,
       (SELECT percentile_cont(ARRAY[0.25, 0.5, 0.75]) WITHIN GROUP (ORDER BY winning)
        FROM alike WHERE winning > 0) AS prices
"""

BUYER = """
SELECT count(*) AS tenders, avg(small)::float8 AS small, avg(single)::float8 AS single
FROM (SELECT avg((offers <= 2)::int) AS small, avg((offers = 1)::int) AS single
      FROM results WHERE buyer_id = %s AND offers IS NOT NULL AND tender_id <> %s
      GROUP BY tender_id) AS tenders
"""

FINISHED = """
SELECT t.id::text, t.title, t.buyer, t.city, r.published, r.offers, r.winning, t.parts
FROM results r JOIN tenders t ON t.id = r.tender_id
WHERE {where} AND r.offers IS NOT NULL AND NOT r.cancelled AND r.part = 1
ORDER BY {order}, r.published DESC LIMIT 5
"""
ALIKE = "cpv LIKE %(cpv)s AND tender_id <> %(id)s"
ALIKE_FINISHED = "r.cpv LIKE %(cpv)s AND r.tender_id <> %(id)s"

BUYER_NAME = """
SELECT buyer_id AS id, buyer AS name, city, province
FROM tenders WHERE buyer_id = %(buyer)s ORDER BY published DESC LIMIT 1
"""

BUYER_CANCELLED = """
SELECT count(*) AS finished, avg(cancelled)::float8 AS cancelled,
       (SELECT sum(cancelled) / nullif(sum(finished), 0) FROM market WHERE industry IS NULL)
       AS cancelled_everywhere,
       (SELECT sum(small) / nullif(sum(tenders), 0) FROM market WHERE industry IS NULL)
       AS small_everywhere
FROM (SELECT avg(cancelled::int) AS cancelled
      FROM results WHERE buyer_id = %(buyer)s GROUP BY tender_id) AS tenders
"""

BUYER_INDUSTRIES = """
SELECT industry, tenders, small, everywhere
FROM (SELECT industry, count(*) AS tenders, avg(small)::float8 AS small
      FROM (SELECT left(cpv, 2) AS industry, avg((offers <= 2)::int) AS small
            FROM results WHERE buyer_id = %(buyer)s AND offers IS NOT NULL
            GROUP BY 1, tender_id) AS tenders
      GROUP BY 1) AS own
JOIN (SELECT industry, sum(small) / nullif(sum(tenders), 0) AS everywhere
      FROM market GROUP BY 1) AS country USING (industry)
ORDER BY tenders DESC, industry LIMIT 5
"""

AVERAGES = """
SELECT sum(small) FILTER (WHERE industry IS NULL)
       / nullif(sum(tenders) FILTER (WHERE industry IS NULL), 0) AS everywhere,
       sum(small) FILTER (WHERE industry = %(industry)s)
       / nullif(sum(tenders) FILTER (WHERE industry = %(industry)s), 0) AS industry
FROM market
"""

FILTERS = (
    OPEN
    + """
SELECT left(cpv, 2) AS industry, province, count(*) AS tenders
FROM tenders t JOIN c ON c.tender_id = t.id GROUP BY 1, 2
"""
)

PROVINCES = """
SELECT province, tenders, small / nullif(tenders, 0) AS small
FROM market WHERE industry IS NOT DISTINCT FROM %s AND province IS NOT NULL
"""

COVERAGE = (
    OPEN
    + """
SELECT (SELECT count(*) FROM tenders) AS tenders,
       (SELECT count(DISTINCT tender_id) FROM results) AS finished,
       (SELECT min(day) FROM downloads) AS since,
       (SELECT max(published) FROM tenders) AS updated,
       (SELECT count(*) FROM c) AS open
"""
)

CHECKED = """
WITH checked AS (
    SELECT f.tender_id, f.part, f.small, r.offers, r.published,
           1::float8 / count(*) OVER (PARTITION BY f.tender_id) AS weight
    FROM forecasts f JOIN results r USING (tender_id, part)
    WHERE r.offers IS NOT NULL AND r.published > f.made
)
"""

TRACK = (
    CHECKED
    + """
SELECT (SELECT count(DISTINCT tender_id) FROM forecasts) AS forecasts,
       (SELECT min(made) FROM forecasts) AS since,
       count(DISTINCT tender_id) AS checked,
       coalesce(sum(weight) FILTER (WHERE (small >= 0.5) = (offers <= 2)), 0) AS right
FROM checked
"""
)

TRACK_RANGES = (
    CHECKED
    + """
SELECT least(floor(small * 5), 4)::int / 5::float8 AS start,
       count(DISTINCT tender_id) AS tenders,
       sum(small * weight) / sum(weight) AS expected,
       coalesce(sum(weight) FILTER (WHERE offers <= 2), 0) / sum(weight) AS actual
FROM checked GROUP BY 1 ORDER BY 1
"""
)

TRACK_RECENT = (
    CHECKED
    + """
SELECT t.id::text, t.title, t.buyer, t.parts, c.part, c.small AS chance, c.offers, c.published
FROM checked c JOIN tenders t ON t.id = c.tender_id
ORDER BY c.published DESC, t.id, c.part LIMIT 8
"""
)


def rows(db: Connection, query: str, parameters: object = None) -> list[dict]:
    with db.cursor(row_factory=dict_row) as cursor:
        return cursor.execute(query, parameters).fetchall()


def stem(word: str) -> str:
    if not word.isalpha() or len(word) < 5:
        return word
    return word[:-2] if len(word) > 6 else word[:-1]


def like_words(text: str) -> list[str] | None:
    words = re.findall(r"[^\W_]+", text.lower())[:8]
    return [f"% {stem(word)}%" for word in words] or None


def search(db: Connection, sort: str, text: str, **filters: object) -> tuple[int, list[dict]]:
    found = rows(db, SEARCH.format(order=SORTS[sort]), filters | {"words": like_words(text)})
    total = found[0]["total"] if found else 0
    for tender in found:
        del tender["total"]
    return total, found


def similar_tenders(db: Connection, tender: dict) -> dict:
    for length in CPV_LENGTHS:
        pattern = {"cpv": (tender["cpv"] or "")[:length] + "%", "id": tender["id"]}
        summary = rows(db, OFFERS.format(where=ALIKE), pattern)[0]
        if summary["tenders"] >= ENOUGH_TENDERS:
            break
    finished = rows(
        db,
        FINISHED.format(where=ALIKE_FINISHED, order="(t.province = %(province)s) DESC"),
        pattern | {"province": tender["province"]},
    )
    return summary | {"exact": length == CPV_LENGTHS[0], "finished": finished}


def region_history(db: Connection, tender: dict) -> float | None:
    found = rows(db, PROVINCES, (tender["industry"],))
    return next((row["small"] for row in found if row["province"] == tender["province"]), None)


def details(db: Connection, tender_id: str) -> dict | None:
    found = rows(db, TENDER, (tender_id,))
    if not found:
        return None
    tender = found[0]
    parts = rows(db, PARTS, (tender_id,))
    chances = [part["chance"] for part in parts if part["chance"] is not None]
    return tender | {
        "chance": sum(chances) / len(chances) if chances else None,
        "all_parts": parts,
        "similar": similar_tenders(db, tender),
        "buyer_history": rows(db, BUYER, (tender["buyer_id"], tender_id))[0],
        "region": region_history(db, tender),
        "averages": rows(db, AVERAGES, {"industry": tender["industry"]})[0],
    }


def buyer_profile(db: Connection, buyer: int) -> dict | None:
    key = {"buyer": buyer}
    found = rows(db, BUYER_NAME, key)
    if not found:
        return None
    return (
        found[0]
        | rows(db, BUYER_CANCELLED, key)[0]
        | {
            "offers": rows(db, OFFERS.format(where="buyer_id = %(buyer)s"), key)[0],
            "industries": rows(db, BUYER_INDUSTRIES, key),
            "recent": rows(
                db, FINISHED.format(where="r.buyer_id = %(buyer)s", order="r.published DESC"), key
            ),
        }
    )


def track_record(db: Connection) -> dict:
    return rows(db, TRACK)[0] | {
        "ranges": rows(db, TRACK_RANGES),
        "recent": rows(db, TRACK_RECENT),
    }
