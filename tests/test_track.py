from datetime import timedelta

import psycopg
import pytest
from factories import CLOSED, NOW, OPEN, PARTED, make_result

from tenderlytics import queries
from tenderlytics.database import save_results
from tenderlytics.predict import load_model, save_forecasts


@pytest.fixture
def db(database_url):
    with psycopg.connect(database_url) as connection:
        connection.execute("DELETE FROM forecasts")
        yield connection
        connection.rollback()


def forecast(db, tender: str, small: float, days_ago: int = 3, part: int = 1) -> None:
    db.execute(
        "INSERT INTO forecasts VALUES (%s, %s, %s, 0, 0, %s)",
        (tender, part, small, NOW - timedelta(days=days_ago)),
    )


def test_forecasts_are_compared_with_later_results(db):
    forecast(db, OPEN, 0.9)
    forecast(db, CLOSED, 0.7)
    forecast(db, PARTED, 0.3)
    forecast(db, PARTED, 0.9, part=2)
    save_results(
        db,
        [
            make_result(0, 1, tender_id=OPEN, published=NOW),
            make_result(0, 6, tender_id=CLOSED, published=NOW),
            make_result(0, 4, tender_id=PARTED, published=NOW),
            make_result(0, 3, tender_id=PARTED, part=2, published=NOW),
        ],
    )
    track = queries.track_record(db)
    assert (track["forecasts"], track["checked"], track["right"]) == (3, 3, 1.5)
    ranges = {row["start"]: row for row in track["ranges"]}
    assert ranges.keys() == {0.2, 0.6, 0.8}
    assert ranges[0.8]["tenders"] == 2
    assert ranges[0.8]["actual"] == pytest.approx(2 / 3)
    assert ranges[0.2]["actual"] == 0
    assert len(track["recent"]) == 4


def test_forecast_made_after_the_result_does_not_count(db):
    forecast(db, CLOSED, 0.9, days_ago=1)
    save_results(db, [make_result(0, 1, tender_id=CLOSED, published=NOW - timedelta(days=2))])
    assert queries.track_record(db)["checked"] == 0


def test_nothing_checked_yet(db):
    track = queries.track_record(db)
    assert (track["checked"], track["right"], track["ranges"], track["recent"]) == (0, 0, [], [])


def test_first_forecast_never_changes(database_url):
    with psycopg.connect(database_url) as db:
        db.execute("DELETE FROM forecasts")
        db.execute("INSERT INTO forecasts VALUES (%s, 1, 5, 0.4, 0.477)", (OPEN,))
        assert save_forecasts(db, load_model()) == 2
        assert save_forecasts(db, load_model()) == 0
        found = db.execute("SELECT small FROM forecasts WHERE tender_id = %s", (OPEN,)).fetchall()
        assert found == [(5,)]
        reasons = dict(db.execute("SELECT tender_id::text, reasons FROM reasons").fetchall())
        assert reasons[OPEN] == {}
        assert reasons[PARTED]


def test_tender_with_a_result_is_no_longer_open(db):
    forecast(db, OPEN, 0.9)
    assert queries.rows(db, queries.COVERAGE)[0]["open"] == 1
    save_results(db, [make_result(0, 1, tender_id=OPEN, published=NOW)])
    assert queries.rows(db, queries.COVERAGE)[0]["open"] == 0
    part = queries.details(db, OPEN)["all_parts"][0]
    assert (part["chance"], part["offers"]) == (pytest.approx(0.9), 1)
