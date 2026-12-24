import os

import psycopg
import pytest
from factories import CLOSED, OPEN, PARTED, make_part, make_result, make_tender

from tenderlytics.database import create_schema, refresh_market, save_results, save_tenders

TEST_DATABASE_URL = os.getenv(
    "TENDERLYTICS_TEST_DATABASE_URL",
    "postgresql://tenderlytics@127.0.0.1:5433/tenderlytics_test",
)


@pytest.fixture(scope="module")
def database_url() -> str:
    try:
        db = psycopg.connect(TEST_DATABASE_URL, connect_timeout=3)
    except psycopg.OperationalError:
        if os.getenv("CI"):
            raise
        pytest.skip("The test database is not running")
    with db:
        db.execute("DROP MATERIALIZED VIEW IF EXISTS market")
        db.execute(
            "DROP TABLE IF EXISTS forecasts, tender_parts, tenders, results, downloads, models, "
            "buyers, changes, terms, reasons, prices"
        )
        create_schema(db)
        save_tenders(
            db,
            [
                make_tender(OPEN, "Sprzątanie szkoły 100%", 5),
                make_tender(CLOSED, "Sprzątanie urzędu", -1),
                make_tender(
                    PARTED, "Dostawa mebli: ŁÓŻKA", 9, kind="Delivery", cpv="39100000", parts=2
                ),
            ],
            [make_part(OPEN), make_part(CLOSED), make_part(PARTED), make_part(PARTED, 2)],
        )
        save_results(db, [make_result(number, number % 4) for number in range(40)])
        refresh_market(db)
    return TEST_DATABASE_URL
