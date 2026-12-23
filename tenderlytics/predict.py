import logging
import pickle

import psycopg

from .config import MODELS_DIR
from .database import connect, create_schema
from .features import HISTORY_SQL, TENDERS_SQL, build_features, read_frame
from .model import CompetitionModel

OPEN_TENDERS_SQL = TENDERS_SQL + " AND t.deadline > now()"

log = logging.getLogger("predict")


def load_model() -> CompetitionModel:
    with (MODELS_DIR / "model.pkl").open("rb") as file:
        model = pickle.load(file)
    if not isinstance(model, CompetitionModel):
        raise TypeError("models/model.pkl is out of date, run the training again")
    return model


def save_forecasts(db: psycopg.Connection, model: CompetitionModel) -> int:
    tenders = read_frame(db, OPEN_TENDERS_SQL)
    db.execute("DELETE FROM forecasts")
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
        log.info("Forecasts saved for %d open tenders", save_forecasts(db, load_model()))


if __name__ == "__main__":
    main()
