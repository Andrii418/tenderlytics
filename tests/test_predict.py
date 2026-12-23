import psycopg
import pytest
from factories import OPEN, PARTED

from tenderlytics.predict import load_model, save_forecasts


def test_saved_model_forecasts_every_part_of_open_tenders(database_url):
    with psycopg.connect(database_url) as db:
        assert save_forecasts(db, load_model()) == 2
        forecasts = db.execute(
            "SELECT tender_id::text, part, small + medium + large FROM forecasts ORDER BY 1, 2"
        ).fetchall()
    assert [row[:2] for row in forecasts] == [(OPEN, 1), (PARTED, 1), (PARTED, 2)]
    assert [row[2] for row in forecasts] == pytest.approx([1, 1, 1])
