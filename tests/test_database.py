from datetime import date, timedelta

import psycopg
import pytest
from factories import CLOSED, NOW, OPEN, make_part, make_result, make_tender

from tenderlytics.database import (
    KEEP_DAYS,
    OWN_BUYER_IDS,
    forget_old,
    join_buyers,
    mark_finished,
    read_buyers,
    save_buyers,
    save_results,
    save_tenders,
    save_terms,
)
from tenderlytics.parsing import Buyer, Terms

SCHOOL, CITY = "8730000001", "8730000002"


@pytest.fixture
def db(database_url):
    with psycopg.connect(database_url) as db:
        save_buyers(
            db,
            [
                Buyer(10, SCHOOL, "Szkoła"),
                Buyer(20, CITY, "Urząd Miasta"),
                Buyer(21, CITY, "Zarząd Dróg"),
                Buyer(40, "9" * 30, "Dwa numery naraz"),
            ],
        )
        yield db


def own_id(national_id: str) -> int:
    return OWN_BUYER_IDS + int(national_id) % OWN_BUYER_IDS


def uuid(number: int) -> str:
    return f"00000000-0000-4000-a000-{number:012d}"


def test_buyer_is_found_by_its_tax_number(db):
    book = read_buyers(db)
    assert book.find(SCHOOL, "Inna nazwa") == 10
    assert book.find(CITY, "ZARZĄD DRÓG") == 21
    assert book.find(CITY, "Straż Miejska") == own_id(CITY)
    assert book.find("8730000003", "Szpital") == own_id("8730000003")
    assert book.find(None, "Szkoła") is None
    book.add([Buyer(10, SCHOOL, "Szkoła nr 1"), Buyer(30, "8730000003", "Szpital")])
    assert book.find(SCHOOL, "Szkoła") == 10
    assert book.find("8730000003", "Szpital") == 30


def test_buyer_met_later_gets_its_earlier_european_tenders(db):
    buyers = {
        uuid(1): (SCHOOL, "Szkoła nr 1", 10),
        uuid(2): (CITY, "Zarząd Dróg", 21),
        uuid(3): (CITY, "Straż Miejska", own_id(CITY)),
    }
    tenders = [
        make_tender(tender, "Dostawa", 9, buyer_id=own_id(national), buyer=name, source="TED")
        for tender, (national, name, _) in buyers.items()
    ]
    results = [
        make_result(100, 1, tender_id=tender, buyer_id=own_id(national))
        for tender, (national, _, _) in buyers.items()
    ]
    lonely = make_result(100, 1, tender_id=uuid(4), buyer_id=own_id(SCHOOL))
    save_tenders(db, tenders, [])
    save_results(db, [*results, lonely])
    join_buyers(db)
    expected = {(tender, buyer) for tender, (_, _, buyer) in buyers.items()}
    found = "SELECT {}::text, buyer_id FROM {} WHERE {} = ANY(%s::uuid[])"
    ids = ([*buyers, uuid(4)],)
    assert set(db.execute(found.format("id", "tenders", "id"), ids)) == expected
    results = db.execute(found.format("tender_id", "results", "tender_id"), ids)
    assert set(results) == expected | {(uuid(4), 10)}


def test_old_data_is_removed(db):
    ancient = NOW - timedelta(days=KEEP_DAYS + 2)
    save_tenders(db, [make_tender(uuid(5), "Stary", -700, published=ancient)], [make_part(uuid(5))])
    save_results(db, [make_result(100, 1, tender_id=uuid(5), published=ancient)])
    save_terms(db, [Terms(name, [{"kind": "other"}], []) for name in (OPEN, CLOSED)])
    mark_finished(db, "ContractNotice", ancient.date(), 1)
    mark_finished(db, "ContractNotice", date.today(), 1)
    forget_old(db)
    gone = "SELECT count(*) FROM {} WHERE {} = %s"
    assert db.execute(gone.format("tenders", "id"), (uuid(5),)).fetchone() == (0,)
    assert db.execute(gone.format("tender_parts", "tender_id"), (uuid(5),)).fetchone() == (0,)
    assert db.execute(gone.format("results", "tender_id"), (uuid(5),)).fetchone() == (0,)
    assert db.execute("SELECT tender_id::text FROM terms").fetchall() == [(OPEN,)]
    assert db.execute("SELECT day FROM downloads").fetchall() == [(date.today(),)]
    assert db.execute(gone.format("tenders", "id"), (CLOSED,)).fetchone() == (1,)
