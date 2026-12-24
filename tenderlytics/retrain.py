import logging
import pickle
from datetime import UTC, date, datetime, timedelta

import pandas as pd
from sklearn.metrics import log_loss

from .database import connect, create_schema
from .features import TENDERS_SQL, build_features, level, read_frame, read_history
from .model import CompetitionModel
from .predict import current_model
from .store import created, current_report, store_model
from .train import evaluate, fit, fit_all, split, tender_weights

COMPARE_DAYS = (90, 60)
REPORT_DAYS = (105, 60)
ENOUGH_TENDERS = 1000

log = logging.getLogger("retrain")


def error(model: CompetitionModel, tenders: pd.DataFrame, features: pd.DataFrame) -> float:
    return log_loss(
        level(tenders["offers"]),
        model.predict_proba(tenders, features.loc[tenders.index]),
        sample_weight=tender_weights(tenders),
        labels=[0, 1, 2],
    )


def period(today: date, days: tuple[int, int]) -> tuple[date, date]:
    return today - timedelta(days=days[0]), today - timedelta(days=days[1])


def newer_is_better(
    current: CompetitionModel, tenders: pd.DataFrame, features: pd.DataFrame, today: date
) -> bool:
    past, unseen = split(tenders, *period(today, COMPARE_DAYS))
    tested = unseen["tender_id"].nunique()
    if tested < ENOUGH_TENDERS:
        log.info("Only %d tenders to compare the models, it is not enough", tested)
        return False
    newer = error(fit(past, features), unseen, features)
    older = error(current, unseen, features)
    log.info("Error on %d tenders: new model %.4f, current %.4f", tested, newer, older)
    return newer < older


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    today = datetime.now(UTC).date()
    with connect() as db:
        create_schema(db)
        if created(current_report(db)).date() > period(today, COMPARE_DAYS)[0]:
            log.info("The current model is less than %d days old", COMPARE_DAYS[0])
            return
        current = current_model(db)
        tenders, history = read_frame(db, TENDERS_SQL), read_history(db)
    features = build_features(tenders, history)
    if not newer_is_better(current, tenders, features, today):
        log.info("The current model stays")
        return
    report = evaluate(tenders, features, *period(today, REPORT_DAYS))
    model = fit_all(tenders, features, report)
    with connect() as db:
        store_model(db, pickle.dumps(model), report)
    log.info("The new model is in use")


if __name__ == "__main__":
    main()
