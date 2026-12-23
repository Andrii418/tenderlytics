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

SEARCH = """
WITH c AS (SELECT tender_id, avg(small) AS chance FROM forecasts GROUP BY tender_id)
SELECT t.id::text, t.title, t.buyer, t.city, t.province, t.kind, left(t.cpv, 2) AS industry,
       t.published, t.deadline, t.parts, c.chance, count(*) OVER () AS total
FROM tenders t JOIN c ON c.tender_id = t.id
CROSS JOIN LATERAL (
    SELECT regexp_replace(lower(concat_ws(' ', '', t.title, t.buyer, t.city)
                          COLLATE "pg_c_utf8"),
                          '[^[:alnum:]]+', ' ', 'g') AS words
) AS s
WHERE t.deadline > now()
  AND (%(industry)s::text IS NULL OR left(t.cpv, 2) = %(industry)s)
  AND (%(province)s::text IS NULL OR t.province = %(province)s)
  AND (%(kind)s::text IS NULL OR t.kind = %(kind)s)
  AND c.chance >= %(min_chance)s
  AND (%(words)s::text[] IS NULL OR concat(s.words,
       translate(s.words, 'ąćęłńóśźż', 'acelnoszz')) LIKE ALL (%(words)s))
ORDER BY {order}, t.id
LIMIT %(limit)s OFFSET %(offset)s
"""

TENDER = """
SELECT id::text, notice_id::text, number, title, buyer, city, province, kind, cpv, buyer_id,
       left(cpv, 2) AS industry, published, deadline, parts, eu_funded, deposit, security
FROM tenders WHERE id = %s
"""

PARTS = """
SELECT p.part, p.description, p.duration, p.price_weight, f.small AS chance
FROM tender_parts p LEFT JOIN forecasts f USING (tender_id, part)
WHERE p.tender_id = %s ORDER BY p.part
"""

SIMILAR = """
WITH alike AS (
    SELECT *, 1::float8 / count(*) OVER (PARTITION BY tender_id) AS weight
    FROM results
    WHERE cpv LIKE %(cpv)s AND offers IS NOT NULL AND tender_id <> %(id)s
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
WHERE r.cpv LIKE %(cpv)s AND r.offers IS NOT NULL AND NOT r.cancelled AND r.part = 1
  AND r.tender_id <> %(id)s
ORDER BY (t.province = %(province)s) DESC, r.published DESC LIMIT 5
"""

FILTERS = """
SELECT left(cpv, 2) AS industry, province, count(*) AS tenders
FROM tenders t WHERE deadline > now() AND EXISTS (SELECT FROM forecasts WHERE tender_id = t.id)
GROUP BY 1, 2
"""

COVERAGE = """
SELECT (SELECT count(*) FROM tenders) AS tenders,
       (SELECT count(DISTINCT tender_id) FROM results) AS finished,
       (SELECT min(day) FROM downloads) AS since,
       (SELECT max(published) FROM tenders) AS updated,
       (SELECT count(DISTINCT tender_id) FROM forecasts JOIN tenders ON id = tender_id
        WHERE deadline > now()) AS open
"""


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
        summary = rows(db, SIMILAR, pattern)[0]
        if summary["tenders"] >= ENOUGH_TENDERS:
            break
    finished = rows(db, FINISHED, pattern | {"province": tender["province"]})
    return summary | {"exact": length == CPV_LENGTHS[0], "finished": finished}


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
    }
