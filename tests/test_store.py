import json
import pickle

import psycopg
import pytest

from tenderlytics import predict, store
from tenderlytics.model import CompetitionModel

OLD, NEW = "2026-01-01T00:00:00+00:00", "2026-06-01T00:00:00+00:00"


@pytest.fixture
def db(database_url):
    with psycopg.connect(database_url) as connection:
        yield connection
        connection.execute("DELETE FROM models")


def use_file(monkeypatch, folder, created: str) -> None:
    (folder / "report.json").write_text(json.dumps({"created": created, "from": "file"}))
    (folder / "model.pkl").write_bytes(pickle.dumps(CompetitionModel()))
    monkeypatch.setattr(store, "MODELS_DIR", folder)
    monkeypatch.setattr(predict, "MODELS_DIR", folder)


def test_newer_model_from_the_database_is_used(db, monkeypatch, tmp_path):
    use_file(monkeypatch, tmp_path, OLD)
    assert store.current_report(db)["from"] == "file"
    assert store.newer_model(db) is None
    store.store_model(db, pickle.dumps(CompetitionModel()), {"created": NEW, "from": "database"})
    assert store.current_report(db)["from"] == "database"
    assert isinstance(predict.current_model(db), CompetitionModel)


def test_newer_file_wins_with_an_older_database_model(db, monkeypatch, tmp_path):
    use_file(monkeypatch, tmp_path, NEW)
    store.store_model(db, b"broken", {"created": OLD, "from": "database"})
    assert store.current_report(db)["from"] == "file"
    assert isinstance(predict.current_model(db), CompetitionModel)


def test_wrong_file_is_refused():
    with pytest.raises(TypeError):
        predict.load_model(pickle.dumps({"a": 1}))


def test_missing_report(db, monkeypatch, tmp_path):
    monkeypatch.setattr(store, "MODELS_DIR", tmp_path)
    assert store.current_report(db) is None
