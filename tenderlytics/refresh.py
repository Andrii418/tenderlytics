import logging
from datetime import date, timedelta

from .collect import collect
from .database import connect
from .predict import load_model, save_forecasts

DAYS = 60


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    today = date.today()
    collect(today - timedelta(days=DAYS), today)
    with connect() as db:
        saved = save_forecasts(db, load_model())
    logging.info("Forecasts saved for %d open tenders", saved)


if __name__ == "__main__":
    main()
