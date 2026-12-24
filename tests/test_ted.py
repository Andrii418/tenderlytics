import json
from datetime import date

import httpx

from tenderlytics import bzp, ted

PROCEDURE = "31c761a7-f845-48fb-a6dd-d9b043b03f53"

TENDER = {
    "procedure-identifier": PROCEDURE,
    "publication-number": "901290-2026",
    "publication-date": "2026-12-24+01:00",
    "identifier-lot": ["LOT-0001", "LOT-0002"],
    "title-proc": {"pol": "Dostawa wyrobów medycznych"},
    "title-lot": {"pol": ["Stenty", "Głowica"]},
    "buyer-name": {"pol": ["Szpital"]},
    "organisation-identifier-buyer": ["NIP 526-167-31-66"],
    "buyer-country-sub": ["PL213"],
    "contract-nature": ["supplies", "supplies"],
    "main-classification-proc": ["33184200"],
    "main-classification-lot": ["33184200", "33141200"],
    "deadline-receipt-tender-date-lot": ["2027-01-08+01:00", "2027-01-08+01:00"],
    "deadline-receipt-tender-time-lot": ["10:00:00+01:00", "10:00:00+01:00"],
    "contract-duration-period-lot": [{"value": "24", "unit": "MONTH"}] * 2,
    "guarantee-required-lot": ["true", "false"],
    "guarantee-required-description-lot": {"pol": ["Wadium 2 000 zł", "Nie dotyczy"]},
    "award-criterion-type-lot": ["price", "quality", "price", "quality"],
    "award-criterion-number-lot": ["60", "40", "60", "40"],
    "selection-criterion-lot": ["slc-stand-other", "slc-abil-ref-supply"],
    "selection-criterion-description-lot": {"pol": ["Ubezpieczenie", "Dwie dostawy"]},
}
RESULT = {
    "procedure-identifier": PROCEDURE,
    "publication-date": "2026-12-24+01:00",
    "identifier-lot": ["LOT-0001", "LOT-0002", "LOT-0003"],
    "main-classification-proc": ["33184200"],
    "main-classification-lot": ["33184200", "33141200", "33141000"],
    "result-lot-identifier": ["LOT-0002", "LOT-0001", "LOT-0003"],
    "winner-selection-status": ["selec-w", "clos-nw", "selec-w"],
    "received-submissions-type-code": ["tenders", "t-sme", "tenders", "t-sme"],
    "received-submissions-type-val": ["3", "1", "1", "0"],
}


def find_buyer(national: str | None, name: str) -> int | None:
    return {("5261673166", "Szpital"): 7}.get((national, name))


def test_european_tender():
    tender, parts, terms, change = ted.parse_tender(TENDER, find_buyer)
    assert (tender.id, tender.number, tender.source) == (PROCEDURE, "901290-2026", "TED")
    assert (tender.buyer_id, tender.province, tender.kind) == (7, "PL12", "Delivery")
    assert tender.deadline.isoformat() == "2027-01-08T10:00:00+01:00"
    assert tender.deposit is True
    assert [(part.part, part.cpv, part.deposit) for part in parts] == [
        (1, "33184200", 2000),
        (2, "33141200", None),
    ]
    assert [(part.duration, part.price_weight) for part in parts] == [(720, 60)] * 2
    assert [item["name"] for item in terms.criteria] == ["Cena", "Jakość"]
    assert [item["kind"] for item in terms.conditions] == ["finance", "experience"]
    assert change is None


def test_later_version_of_a_notice_is_a_change():
    notice = TENDER | {"change-notice-version-identifier": "1"}
    tender, _, _, change = ted.parse_tender(notice, find_buyer)
    assert (change.tender_id, change.deadline) == (tender.id, tender.deadline)


def test_offers_belong_to_the_right_parts():
    results = {row.part: row for row in ted.parse_results(RESULT, find_buyer)}
    assert {part: row.offers for part, row in results.items()} == {2: 3, 1: None, 3: 1}
    assert [results[part].cancelled for part in (1, 2, 3)] == [True, False, False]
    assert results[2].cpv == "33141200"


def test_unclear_numbers_of_offers_are_left_out():
    notice = RESULT | {"received-submissions-type-code": ["tenders", "t-sme", "t-sme", "t-sme"]}
    assert {row.offers for row in ted.parse_results(notice, find_buyer)} == {None}


def test_unfinished_parts_are_left_out():
    notice = RESULT | {"winner-selection-status": ["selec-w", "open-nw", "selec-w"]}
    assert [row.part for row in ted.parse_results(notice, find_buyer)] == [2, 3]


def test_incomplete_notices_are_skipped():
    assert ted.parse_tender({"publication-number": "1-2026"}, find_buyer) is None
    assert ted.parse_results({"publication-number": "1-2026"}, find_buyer) == []


def test_all_pages_are_read(monkeypatch):
    monkeypatch.setattr(bzp.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(ted, "PAGE_SIZE", 2)
    pages = {1: [{"n": 1}, {"n": 2}], 2: [{"n": 3}]}
    asked = []

    def answer(request):
        question = json.loads(request.content)
        asked.append(question["query"])
        return httpx.Response(200, json={"notices": pages[question["page"]]})

    board = ted.EuBoard(httpx.MockTransport(answer))
    assert len(list(board.day(ted.TENDERS, date(2026, 12, 21)))) == 3
    assert "publication-date=20261221 AND notice-type=cn-standard" in asked[0]
