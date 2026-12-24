import logging
from datetime import date, timedelta

from .collect import collect
from .database import connect, forget_old, refresh_market
from .predict import current_model, save_forecasts

DAYS = 60

log = logging.getLogger("refresh")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    today = date.today()
    collect(today - timedelta(days=DAYS), today)
    with connect() as db:
        log.info("Forecasts saved for %d tenders", save_forecasts(db, current_model(db)))
        forget_old(db)
        refresh_market(db)


if __name__ == "__main__":
    main()
