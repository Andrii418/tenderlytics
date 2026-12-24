from datetime import UTC, datetime, timedelta

from tenderlytics.parsing import Result, Tender, TenderPart

NOW = datetime.now(UTC)
OPEN, CLOSED, PARTED = (f"00000000-0000-4000-8000-00000000000{n}" for n in (1, 2, 3))


def make_tender(identifier: str, title: str, days: int, **changes) -> Tender:
    values = dict.fromkeys(Tender._fields) | {
        "id": identifier,
        "notice_id": identifier,
        "number": "2026/BZP 1",
        "title": title,
        "kind": "Services",
        "cpv": "90910000",
        "buyer_id": 1,
        "buyer": "Szkoła w Tarnowie",
        "city": "Tarnów",
        "province": "PL12",
        "published": NOW - timedelta(days=5),
        "deadline": NOW + timedelta(days=days),
        "parts": 1,
        "source": "BZP",
    }
    return Tender(**values | changes)


def make_part(identifier: str, part: int = 1) -> TenderPart:
    return TenderPart(identifier, part, f"Opis {part}", "90910000", None, 30, 60, None)


def make_result(number: int, offers: int, **changes) -> Result:
    values = dict.fromkeys(Result._fields) | {
        "tender_id": f"00000000-0000-4000-9000-{number:012d}",
        "part": 1,
        "published": NOW - timedelta(days=30),
        "kind": "Services",
        "cpv": "90910000",
        "buyer_id": 1 if number < 4 else 2,
        "province": "PL12",
        "cancelled": False,
        "offers": offers,
        "lowest": 1000,
        "highest": 1500,
        "winning": 1000,
    }
    return Result(**values | changes)
