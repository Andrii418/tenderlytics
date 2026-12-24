from datetime import timedelta

import psycopg
import pytest
from factories import NOW, OPEN, PARTED, make_result

from tenderlytics.database import save_results
from tenderlytics.features import read_history
from tenderlytics.model import REASONS
from tenderlytics.predict import load_model, save_forecasts


def test_history_keeps_every_finished_part(database_url):
    with psycopg.connect(database_url) as db:
        save_results(db, [make_result(50, offers, part=offers) for offers in (3, 5)])
        history = read_history(db)
        db.rollback()
    assert len(history) == 42
    assert sorted(history["offers"]) == sorted([*(number % 4 for number in range(40)), 3, 5])
    assert history["tender_id"].nunique() == 41
    assert set(history["cpv"]) == {"90910000"}
    assert abs(history["published"].max() - (NOW - timedelta(days=30))) < timedelta(seconds=1)


def test_saved_model_forecasts_every_part_of_open_tenders(database_url):
    with psycopg.connect(database_url) as db:
        assert save_forecasts(db, load_model()) == 2
        assert save_forecasts(db, load_model()) == 0
        reasons = dict(db.execute("SELECT tender_id::text, reasons FROM reasons").fetchall())
        forecasts = db.execute(
            "SELECT tender_id::text, part, small + medium + large FROM forecasts ORDER BY 1, 2"
        ).fetchall()
    assert [row[:2] for row in forecasts] == [(OPEN, 1), (PARTED, 1), (PARTED, 2)]
    assert [row[2] for row in forecasts] == pytest.approx([1, 1, 1])
    assert reasons.keys() == {OPEN, PARTED}
    assert all(row.keys() == REASONS.keys() for row in reasons.values())
