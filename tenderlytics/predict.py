import logging
import pickle

import psycopg

from .config import MODELS_DIR
from .database import connect, create_schema
from .features import HISTORY_SQL, TENDERS_SQL, build_features, read_frame
from .model import CompetitionModel
from .store import newer_model

NEW_TENDERS_SQL = (
    TENDERS_SQL
    + """ AND t.deadline > now() AND r.tender_id IS NULL
AND NOT EXISTS (SELECT FROM forecasts f WHERE f.tender_id = t.id AND f.part = p.part)"""
)

log = logging.getLogger("predict")


def load_model(file: bytes | None = None) -> CompetitionModel:
    model = pickle.loads(file or (MODELS_DIR / "model.pkl").read_bytes())
    if not isinstance(model, CompetitionModel):
        raise TypeError("The saved model is out of date, run the training again")
    return model


def current_model(db: psycopg.Connection) -> CompetitionModel:
    return load_model(newer_model(db))


def save_forecasts(db: psycopg.Connection, model: CompetitionModel) -> int:
    tenders = read_frame(db, NEW_TENDERS_SQL)
    if not tenders.empty:
        features = build_features(tenders, read_frame(db, HISTORY_SQL))
        chances = model.predict_proba(tenders, features)
        with db.cursor() as cursor:
            with cursor.copy(
                "COPY forecasts (tender_id, part, small, medium, large) FROM STDIN"
            ) as copy:
                for (tender, part), row in zip(
                    tenders[["tender_id", "part"]].itertuples(index=False), chances, strict=True
                ):
                    copy.write_row((tender, part, *row.tolist()))
    db.commit()
    return tenders["tender_id"].nunique()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with connect() as db:
        create_schema(db)
        log.info("Forecasts saved for %d new tenders", save_forecasts(db, current_model(db)))


if __name__ == "__main__":
    main()
