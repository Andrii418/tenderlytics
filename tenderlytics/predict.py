import logging
import pickle

import pandas as pd
import psycopg
from psycopg.types.json import Jsonb

from .config import MODELS_DIR
from .database import connect, create_schema, insert
from .features import (
    LEVELS,
    TENDERS_SQL,
    build_features,
    limit_parts,
    read_frame,
    read_history,
)
from .model import REASONS, CompetitionModel
from .store import newer_model

UNEXPLAINED = "NOT EXISTS (SELECT FROM reasons e WHERE e.tender_id = t.id)"
NEW_TENDERS_SQL = f"""
{TENDERS_SQL} AND t.deadline > now() AND r.tender_id IS NULL AND ({UNEXPLAINED} OR NOT EXISTS
    (SELECT FROM forecasts f WHERE f.tender_id = t.id AND f.part = p.part))
"""
SAVED_SQL = f"""
SELECT f.tender_id::text, f.part, f.small AS saved
FROM forecasts f JOIN tenders t ON t.id = f.tender_id
WHERE t.deadline > now() AND {UNEXPLAINED}
"""
KEYS = ["tender_id", "part"]
AGREEMENT = 0.1

log = logging.getLogger("predict")


def load_model(file: bytes | None = None) -> CompetitionModel:
    model = pickle.loads(file or (MODELS_DIR / "model.pkl").read_bytes())
    if not isinstance(model, CompetitionModel):
        raise TypeError("The saved model is out of date, run the training again")
    return model


def current_model(db: psycopg.Connection) -> CompetitionModel:
    return load_model(newer_model(db))


def save(db: psycopg.Connection, table: str, rows: pd.DataFrame) -> None:
    insert(db, table, rows.itertuples(index=False), "DO NOTHING")


def reasons_for(saved: pd.DataFrame, explained: pd.DataFrame) -> pd.DataFrame:
    means = explained.merge(saved, on=KEYS).drop(columns="part").groupby("tender_id").mean()
    agreed = (means["chance"] - means["saved"]).abs() <= AGREEMENT
    changes = means[list(REASONS)].round(3).to_dict("records")
    reasons = [Jsonb(row if sure else {}) for row, sure in zip(changes, agreed, strict=True)]
    return pd.DataFrame({"tender_id": means.index, "reasons": reasons})


def save_forecasts(db: psycopg.Connection, model: CompetitionModel) -> int:
    tenders = read_frame(db, NEW_TENDERS_SQL)
    if tenders.empty:
        return 0
    features = build_features(tenders, read_history(db))
    chances = pd.DataFrame(model.predict_proba(tenders, features), tenders.index, LEVELS)
    save(db, "forecasts", tenders[KEYS].join(chances))
    known = limit_parts(tenders)
    explained = known[KEYS].join(model.explain(known, features.loc[known.index]))
    save(db, "reasons", reasons_for(read_frame(db, SAVED_SQL), explained))
    if model.prices:
        prices = model.prices.predict(tenders, features)
        save(db, "prices", tenders.loc[prices.index, KEYS].join(prices))
    db.commit()
    return tenders["tender_id"].nunique()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with connect() as db:
        create_schema(db)
        log.info("Forecasts saved for %d tenders", save_forecasts(db, current_model(db)))


if __name__ == "__main__":
    main()
