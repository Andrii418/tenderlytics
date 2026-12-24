from datetime import datetime, timedelta
from xml.etree import ElementTree

import psycopg
import pytest
from factories import CLOSED, NOW, OPEN, PARTED, make_result, make_tender
from fastapi.testclient import TestClient

from tenderlytics import api
from tenderlytics.database import (
    MOVE_DEADLINES,
    insert,
    move_deadlines,
    save_changes,
    save_results,
    save_tenders,
    save_terms,
)
from tenderlytics.feed import build_feed, calendar_line
from tenderlytics.parsing import Change, Terms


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
    assert tender["averages"] == pytest.approx({"everywhere": 0.75, "industry": 0.75})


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
    used = {item["id"]: item["tenders"] for item in options["industries"] if item["tenders"]}
    assert used == {"90": 1, "39": 1}
    names = {item["id"]: item["name"] for item in options["provinces"]}
    assert names["PL12"] == {"pl": "małopolskie", "en": "Lesser Poland"}
    assert client.get("/api/report").json()["open"] == 2
    assert client.get("/api/health").json() == {"status": "ok"}


def test_feed_contains_new_tenders_for_the_filters(client):
    response = client.get("/api/feed?industry=39&min_chance=0.3")
    assert response.headers["content-type"].startswith("application/rss+xml")
    channel = ElementTree.fromstring(response.content).find("channel")
    assert channel.findtext("title") == "Tenderlytics: Meble i wyposażenie"
    items = channel.findall("item")
    assert [item.findtext("title") for item in items] == ["40%: Dostawa mebli: ŁÓŻKA"]
    assert items[0].findtext("link") == f"http://testserver/?tender={PARTED}"
    assert len(ElementTree.fromstring(client.get("/api/feed").content).findall(".//item")) == 2
    english = ElementTree.fromstring(client.get("/api/feed?industry=39&lang=en").content)
    assert english.findtext("channel/title") == "Tenderlytics: Furniture and furnishings"
    assert "Chance of at most 2 offers: 40%" in english.findtext(".//item/description")


def test_feed_survives_strange_characters():
    tender = {"id": OPEN, "title": "Remont \x0b<b> & \x00", "buyer": "Urząd", "city": None}
    tender |= {"chance": 0.5, "published": NOW, "deadline": NOW}
    item = ElementTree.fromstring(build_feed("http://site/", "Nowe", [tender], "pl")).find(
        ".//item"
    )
    assert item.findtext("title") == "50%: Remont <b> & "


def test_buyer_profile(client):
    buyer = client.get("/api/buyers/1").json()
    assert (buyer["name"], buyer["finished"], buyer["cancelled"]) == ("Szkoła w Tarnowie", 4, 0)
    assert buyer["offers"]["shares"] == pytest.approx([0.25, 0.25, 0.25, 0.25, 0, 0, 0])
    assert buyer["small_everywhere"] == pytest.approx(0.75)
    assert buyer["industries"] == [
        {"industry": "90", "tenders": 4, "small": 0.75, "everywhere": 0.75}
    ]
    assert buyer["open"] == 2
    assert [tender["id"] for tender in buyer["tenders"]] == [OPEN, PARTED]
    assert client.get("/api/buyers/77").status_code == 404
    assert client.get("/api/buyers/99999999999").status_code == 422


def test_map_shows_every_province(client):
    provinces = {row["id"]: row for row in client.get("/api/map?industry=90").json()}
    assert len(provinces) == 16
    assert provinces["PL12"] == {
        "id": "PL12",
        "open": 1,
        "tenders": 40,
        "small": 0.75,
    }
    assert provinces["PL14"]["small"] is None
    everything = {row["id"]: row for row in client.get("/api/map").json()}
    assert (everything["PL12"]["open"], everything["PL12"]["tenders"]) == (2, 40)


def test_newer_result_replaces_the_older_one(database_url):
    with psycopg.connect(database_url) as db:
        newer = make_result(900, 5, published=NOW)
        insert(db, "results", [make_result(900, 1)], "DO NOTHING")
        save_results(db, [newer])
        save_results(db, [make_result(900, 2, published=NOW - timedelta(days=60))])
        found = db.execute("SELECT offers FROM results WHERE tender_id = %s", (newer.tender_id,))
        assert found.fetchone() == (5,)
        db.rollback()


def test_tenders_can_be_limited_to_one_source(client):
    assert client.get("/api/tenders?source=BZP").json()["total"] == 2
    assert client.get("/api/tenders?source=TED").json()["total"] == 0
    assert client.get("/api/tenders?source=XYZ").status_code == 422


def test_chosen_tenders_keep_their_order_and_include_closed_ones(client):
    found = client.get(f"/api/chosen?id={CLOSED}&id={PARTED}&id={OPEN}").json()
    assert [tender["id"] for tender in found] == [CLOSED, PARTED, OPEN]
    assert client.get("/api/chosen").status_code == 422
    assert client.get("/api/chosen?id=1").status_code == 422


def test_calendar_has_deadlines(client):
    response = client.get(f"/api/calendar.ics?id={OPEN}&id={PARTED}&lang=en")
    assert response.headers["content-type"].startswith("text/calendar")
    text = response.content.decode()
    assert text.count("BEGIN:VEVENT") == 2
    assert f"URL:http://testserver/?tender={OPEN}\r\n" in text
    assert "SUMMARY:Offer deadline: Sprzątanie szkoły 100%" in text


def test_calendar_escapes_text_and_folds_long_lines():
    line = calendar_line("SUMMARY", "Dostawa; łóżka, szafy\n" + "ą" * 80)
    assert line.startswith("SUMMARY:Dostawa\\; łóżka\\, szafy\\n")
    pieces = line.split("\r\n")
    assert all(len(piece.encode()) <= 75 for piece in pieces)
    assert "".join([pieces[0], *(piece[1:] for piece in pieces[1:])]).count("ą") == 80


def test_matches_hold_only_what_the_browser_needs(client):
    found = {tender["id"]: tender for tender in client.get("/api/matches").json()}
    assert found.keys() == {OPEN, PARTED}
    assert found[OPEN] == {
        "id": OPEN,
        "title": "Sprzątanie szkoły 100%",
        "city": "Tarnów",
        "cpv": "90910000",
        "province": "PL12",
        "kind": "Services",
        "source": "BZP",
        "chance": 0.9,
    }
    assert client.get("/api/words").json()["sprzat"][1]


def test_changed_deadline_and_terms_are_shown(client, database_url):
    before = client.get(f"/api/tenders/{OPEN}").json()
    assert (before["first_deadline"], before["changed"], before["conditions"]) == (None,) * 3
    later, first = NOW + timedelta(days=20), NOW + timedelta(days=5)
    with psycopg.connect(database_url) as db:
        save_changes(db, [Change(OPEN, NOW - timedelta(days=2), None), Change(OPEN, NOW, later)])
        save_terms(db, [Terms(OPEN, [], [{"name": "Cena", "weight": 60}])])
        save_tenders(db, [make_tender(OPEN, "Inny tytuł", 99, first_deadline=first)], [])
        move_deadlines(db)
        save_tenders(db, [make_tender(OPEN, "Inny tytuł", 99, first_deadline=later)], [])
        move_deadlines(db)
    after = client.get(f"/api/tenders/{OPEN}").json()
    assert datetime.fromisoformat(after["deadline"]) == later
    assert datetime.fromisoformat(after["first_deadline"]) == NOW + timedelta(days=5)
    assert len(after["changed"]) == 2
    assert after["criteria"] == [{"name": "Cena", "weight": 60}]


def test_original_version_of_a_notice_sets_the_first_deadline(database_url):
    name = "00000000-0000-4000-8000-000000000050"
    original = make_tender(name, "Dostawa", 3, first_deadline=NOW + timedelta(days=3))
    later = make_tender(
        name, "Dostawa", 9, published=NOW, first_deadline=NOW + timedelta(days=9), source="TED"
    )
    with psycopg.connect(database_url) as db:
        for versions in ([later, original], [original, later]):
            db.execute("DELETE FROM tenders WHERE id = %s", (name,))
            save_changes(db, [Change(name, NOW, later.deadline)])
            for version in versions:
                save_tenders(db, [version], [])
            db.execute(MOVE_DEADLINES)
            found = db.execute(
                "SELECT published, first_deadline, deadline FROM tenders WHERE id = %s", (name,)
            ).fetchone()
            assert found == (original.published, original.first_deadline, later.deadline)
        db.rollback()


def test_missing_database_gives_a_clear_answer(monkeypatch):
    monkeypatch.setattr(api, "DATABASE_URL", "postgresql://nobody@127.0.0.1:1/nothing")
    monkeypatch.setattr(api, "DATABASE_TIMEOUT", 0.5)
    with TestClient(api.app) as test_client:
        assert test_client.get("/api/health").status_code == 200
        assert test_client.get("/api/tenders").status_code == 503
