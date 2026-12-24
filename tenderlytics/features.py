import numpy as np
import pandas as pd
import psycopg

LEVELS = ["small", "medium", "large"]
SMALL_UP_TO = 2
MEDIUM_UP_TO = 5

TENDERS_SQL = """
SELECT t.id::text AS tender_id, p.part, t.title, p.description, t.kind, t.procedure, p.cpv,
       t.buyer_id, t.buyer_sector, t.province, t.published, t.parts, t.eu_funded, t.source,
       coalesce(t.first_deadline, t.deadline) AS deadline, t.deposit, t.security, t.conditions,
       p.value, p.duration, p.price_weight, p.deposit AS deposit_amount,
       t.required_amount,
       r.offers, r.published AS result_published,
       CASE WHEN NOT r.cancelled THEN r.winning END AS winning
FROM tenders t
JOIN tender_parts p ON p.tender_id = t.id
LEFT JOIN results r ON r.tender_id = t.id AND r.part = p.part
WHERE p.cpv IS NOT NULL
"""
HISTORY_SQL = """
SELECT min(buyer_id) AS buyer_id, extract(epoch FROM published)::bigint AS published,
       string_agg(concat_ws(' ', cpv, offers, province), ',') AS parts
FROM results WHERE offers IS NOT NULL AND cpv IS NOT NULL
GROUP BY tender_id, published
"""

HISTORY_KEYS = {
    "group": ["cpv3"],
    "category": ["cpv5"],
    "exact": ["cpv"],
    "region": ["cpv3", "province"],
    "buyer": ["buyer_id"],
    "buyer_industry": ["buyer_id", "cpv2"],
    "buyer_category": ["buyer_id", "cpv5"],
}
PART = r"(?P<cpv>\S+) (?P<offers>\d+)(?: (?P<province>\S+))?"
PRIOR_WEIGHT = 5
CATEGORIES = ["kind", "procedure", "cpv2", "province", "buyer_sector", "source"]
MOST_PARTS = 10
SEED = 7


def read_frame(db: psycopg.Connection, query: str) -> pd.DataFrame:
    with db.cursor() as cursor:
        cursor.execute(query)
        names = [column.name for column in cursor.description]
        return pd.DataFrame(cursor.fetchall(), columns=names)


def read_history(db: psycopg.Connection) -> pd.DataFrame:
    tenders = read_frame(db, HISTORY_SQL).rename_axis("tender_id").reset_index()
    tenders["published"] = pd.to_datetime(tenders["published"], unit="s", utc=True).dt.as_unit("us")
    history = tenders.assign(parts=tenders["parts"].str.split(",")).explode("parts")
    parts = history.pop("parts").str.extract(PART)
    return history.assign(**parts.astype({"offers": int}))


def limit_parts(tenders: pd.DataFrame) -> pd.DataFrame:
    order = tenders.sample(frac=1, random_state=SEED).groupby("tender_id").cumcount()
    return tenders[order.reindex(tenders.index) < MOST_PARTS]


def add_industry(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.assign(
        cpv2=frame["cpv"].str[:2], cpv3=frame["cpv"].str[:3], cpv5=frame["cpv"].str[:5]
    )


def level(offers: pd.Series) -> np.ndarray:
    return np.digitize(offers, [SMALL_UP_TO + 1, MEDIUM_UP_TO + 1])


def one_row_per_tender(history: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    rows = history.dropna(subset=keys).assign(
        log_offers=lambda frame: np.log1p(frame["offers"]),
        small=lambda frame: (frame["offers"] <= SMALL_UP_TO).astype(float),
    )
    return (
        rows.groupby(["tender_id", "published", *keys], sort=False)[["log_offers", "small"]]
        .mean()
        .reset_index()
        .sort_values("published")
    )


def past_results(tenders: pd.DataFrame, history: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    rows = one_row_per_tender(history, keys)
    grouped = rows.groupby(keys, sort=False)
    known = rows[["published", *keys]].assign(
        seen=grouped.cumcount() + 1,
        log_offers=grouped["log_offers"].cumsum(),
        small=grouped["small"].cumsum(),
    )
    asked = tenders[["published", *keys]].reset_index(names="row").sort_values("published")
    types = {key: known[key].dtype for key in ("published", *keys)}
    found = pd.merge_asof(
        asked.astype(types), known, on="published", by=keys, allow_exact_matches=False
    ).set_index("row")
    seen = found["seen"].fillna(0)
    prior_log, prior_small = rows["log_offers"].mean(), rows["small"].mean()
    return pd.DataFrame(
        {
            "offers": (found["log_offers"].fillna(0) + PRIOR_WEIGHT * prior_log)
            / (seen + PRIOR_WEIGHT),
            "small": (found["small"].fillna(0) + PRIOR_WEIGHT * prior_small)
            / (seen + PRIOR_WEIGHT),
        }
    ).reindex(tenders.index)


def build_features(tenders: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    tenders, history = add_industry(tenders), add_industry(history)
    days = (tenders["deadline"] - tenders["published"]).dt.total_seconds() / 86400
    features = pd.DataFrame(
        {
            "parts": tenders["parts"],
            "days_to_apply": days.where(days.between(0, 365)),
            "log_value": np.log1p(tenders["value"].astype(float)),
            "log_deposit": np.log1p(tenders["deposit_amount"].astype(float)),
            "log_required": np.log1p(tenders["required_amount"].astype(float)),
        },
        index=tenders.index,
    )
    for name in ("eu_funded", "deposit", "security", "conditions", "duration", "price_weight"):
        features[name] = pd.to_numeric(tenders[name].astype("Float64"), errors="coerce").astype(
            float
        )
    for name in CATEGORIES:
        features[name] = tenders[name]
    for name, keys in HISTORY_KEYS.items():
        past = past_results(tenders, history, keys)
        for column in past:
            features[f"{name}_{column}"] = past[column]
    return features
