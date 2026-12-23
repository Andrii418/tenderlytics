from datetime import timedelta

import psycopg
import pytest
from factories import CLOSED, NOW, OPEN, PARTED, make_result
from fastapi.testclient import TestClient

from tenderlytics import api
from tenderlytics.database import insert, save_results


@pytest.fixture(scope="module")
def client(database_url):
    with psycopg.connect(database_url) as db, db.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO forecasts VALUES (%s, %s, %s, %s, %s)",
            [
                (OPEN, 1, 0.9, 0.08, 0.02),
                (CLOSED, 1, 0.99, 0.01, 0),
                (PARTED, 1, 0.2, 0.4, 0.4),
                (PARTED, 2, 0.6, 0.3, 0.1),
            ],
        )
    patch = pytest.MonkeyPatch()
    patch.setattr(api, "DATABASE_URL", database_url)
    with TestClient(api.app) as test_client:
        yield test_client
    patch.undo()


def titles(client, query: str = "") -> list[str]:
    return [tender["title"] for tender in client.get(f"/api/tenders{query}").json()["tenders"]]


def test_only_open_tenders_are_listed_best_chance_first(client):
    page = client.get("/api/tenders?sort=chance").json()
    assert (page["total"], page["pages"]) == (2, 1)
    assert [tender["id"] for tender in page["tenders"]] == [OPEN, PARTED]
    assert page["tenders"][1]["chance"] == pytest.approx(0.4)


def test_filters(client):
    assert titles(client, "?industry=39") == ["Dostawa mebli: ŁÓŻKA"]
    assert titles(client, "?kind=Services") == ["Sprzątanie szkoły 100%"]
    assert titles(client, "?min_chance=0.8") == ["Sprzątanie szkoły 100%"]
    assert titles(client, "?province=PL14") == []
    assert titles(client, "?sort=deadline&page=2") == []


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("szkoły tarnów", 2),
        ("sprzatanie szkole", 1),
        ("SPRZĄTANIA", 1),
        ("łóżko", 1),
        ("MEBLI", 1),
        ("100%", 1),
        ("koła", 0),
        ("%", 2),
        ("'; DROP TABLE tenders", 0),
    ],
)
def test_search_matches_beginnings_of_words(client, text, found):
    assert client.get("/api/tenders", params={"q": text}).json()["total"] == found


def test_details_explain_the_forecast(client):
    tender = client.get(f"/api/tenders/{OPEN}").json()
    assert tender["chance"] == pytest.approx(0.9)
    similar = tender["similar"]
    assert (similar["tenders"], similar["exact"]) == (40, True)
    assert similar["shares"] == pytest.approx([0.25, 0.25, 0.25, 0.25, 0, 0, 0])
    assert similar["price_gap"] == 1.5
    assert similar["prices"] == [1000, 1000, 1000]
    assert tender["buyer_history"]["tenders"] == 4
    assert tender["buyer_history"]["small"] == pytest.approx(0.75)


def test_every_part_has_its_own_chance(client):
    parts = client.get(f"/api/tenders/{PARTED}").json()["all_parts"]
    assert [part["chance"] for part in parts] == pytest.approx([0.2, 0.6])


def test_wrong_requests(client):
    assert client.get("/api/tenders/00000000-0000-4000-8000-000000000099").status_code == 404
    assert client.get("/api/tenders/abc").status_code == 422
    assert client.get("/api/tenders?sort=price").status_code == 422
    assert client.get("/api/tenders?industry=4%27").status_code == 422


def test_filter_options_and_report(client):
    options = client.get("/api/filters").json()
    assert {option["id"]: option["tenders"] for option in options["industries"]} == {
        "90": 1,
        "39": 1,
    }
    assert client.get("/api/report").json()["open"] == 2
    assert client.get("/api/health").json() == {"status": "ok"}


def test_newer_result_replaces_the_older_one(database_url):
    with psycopg.connect(database_url) as db:
        newer = make_result(900, 5, published=NOW)
        insert(db, "results", [make_result(900, 1)], "DO NOTHING")
        save_results(db, [newer])
        save_results(db, [make_result(900, 2, published=NOW - timedelta(days=60))])
        found = db.execute("SELECT offers FROM results WHERE tender_id = %s", (newer.tender_id,))
        assert found.fetchone() == (5,)
        db.rollback()


def test_missing_database_gives_a_clear_answer(monkeypatch):
    monkeypatch.setattr(api, "DATABASE_URL", "postgresql://nobody@127.0.0.1:1/nothing")
    monkeypatch.setattr(api, "DATABASE_TIMEOUT", 0.5)
    with TestClient(api.app) as test_client:
        assert test_client.get("/api/health").status_code == 200
        assert test_client.get("/api/tenders").status_code == 503
