import re
from collections.abc import Callable, Iterator
from datetime import date, datetime

from .bzp import Board
from .config import EU_NOTICES_URL
from .parsing import (
    CONDITION_LENGTH,
    DESCRIPTION_LENGTH,
    Change,
    Result,
    Tender,
    TenderPart,
    Terms,
    clean,
    deposits,
    national_id,
    shorten,
)

PAGE_SIZE = 250
TENDERS = "cn-standard"
RESULTS = "can-standard"
SHARED_FIELDS = [
    "publication-number",
    "procedure-identifier",
    "publication-date",
    "identifier-lot",
    "buyer-name",
    "organisation-identifier-buyer",
    "buyer-country-sub",
    "contract-nature",
    "main-classification-proc",
    "main-classification-lot",
]
FIELDS = {
    TENDERS: [
        *SHARED_FIELDS,
        "title-proc",
        "title-lot",
        "buyer-city",
        "buyer-legal-type",
        "procedure-type",
        "deadline-receipt-tender-date-lot",
        "deadline-receipt-tender-time-lot",
        "estimated-value-lot",
        "estimated-value-cur-lot",
        "contract-duration-period-lot",
        "guarantee-required-lot",
        "guarantee-required-description-lot",
        "award-criterion-name-lot",
        "award-criterion-type-lot",
        "award-criterion-number-lot",
        "selection-criterion-lot",
        "selection-criterion-description-lot",
        "eu-funds-programme-lot",
        "change-notice-version-identifier",
    ],
    RESULTS: [
        *SHARED_FIELDS,
        "result-lot-identifier",
        "winner-selection-status",
        "received-submissions-type-code",
        "received-submissions-type-val",
    ],
}
KINDS = {"works": "Works", "supplies": "Delivery", "services": "Services"}
CRITERIA = {"price": "Cena", "cost": "Koszt", "quality": "Jakość"}
CONDITIONS = {
    "slc-suit": "licence",
    "slc-stand": "finance",
    "slc-abil": "experience",
}
DAYS = {"DAY": 1, "WEEK": 7, "MONTH": 30, "YEAR": 365}
PROVINCES = {
    "PL21": "PL12",
    "PL22": "PL24",
    "PL41": "PL30",
    "PL42": "PL32",
    "PL43": "PL08",
    "PL51": "PL02",
    "PL52": "PL16",
    "PL61": "PL04",
    "PL62": "PL28",
    "PL63": "PL22",
    "PL71": "PL10",
    "PL72": "PL26",
    "PL81": "PL06",
    "PL82": "PL18",
    "PL84": "PL20",
    "PL91": "PL14",
    "PL92": "PL14",
}
UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")

FindBuyer = Callable[[str | None, str], int | None]


class EuBoard(Board):
    def day(self, notice_type: str, day: date) -> Iterator[dict]:
        question = {
            "query": f"buyer-country=POL AND publication-date={day:%Y%m%d} "
            f"AND notice-type={notice_type}",
            "fields": FIELDS[notice_type],
            "limit": PAGE_SIZE,
            "page": 1,
        }
        while True:
            page = self.ask("POST", EU_NOTICES_URL, json=question)["notices"]
            yield from page
            if len(page) < PAGE_SIZE:
                return
            question["page"] += 1


def polish(value: object) -> object:
    if isinstance(value, dict):
        return value.get("pol") or next(iter(value.values()), None)
    return value


def values(notice: dict, name: str) -> list:
    value = polish(notice.get(name))
    return value if isinstance(value, list) else [] if value is None else [value]


def first(notice: dict, name: str) -> str | None:
    found = values(notice, name)
    return clean(str(found[0])) if found else None


def by_lot(notice: dict, name: str, lots: int) -> list:
    found = values(notice, name)
    return found if len(found) == lots else [None] * lots


def first_lot(notice: dict, name: str, lots: int) -> list:
    found = values(notice, name)
    return found[: len(found) // lots] if len(found) % lots == 0 else []


def lot_number(lot: str) -> int | None:
    match = re.search(r"\d+$", lot)
    return int(match[0]) if match and int(match[0]) < 32000 else None


def procedure(notice: dict) -> str | None:
    match = UUID.fullmatch(str(notice.get("procedure-identifier") or ""))
    return match[0] if match else None


def published(notice: dict) -> str:
    return notice["publication-date"][:10] + "T00:00:00+00:00"


def province(notice: dict) -> str | None:
    return PROVINCES.get((first(notice, "buyer-country-sub") or "")[:4])


def buyer(notice: dict, find_buyer: FindBuyer) -> tuple[int | None, str]:
    name = first(notice, "buyer-name") or ""
    national = national_id(" ".join(map(str, values(notice, "organisation-identifier-buyer")[:1])))
    return find_buyer(national, name), name


def number(value: object) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def deadline(notice: dict) -> datetime | None:
    day = first(notice, "deadline-receipt-tender-date-lot")
    time = first(notice, "deadline-receipt-tender-time-lot") or "23:59:00" + (day or "")[10:]
    try:
        return datetime.fromisoformat(f"{day[:10]}T{time}") if day else None
    except ValueError:
        return None


def duration(period: dict | None) -> int | None:
    if not period or not str(period.get("value")).isdigit():
        return None
    days = int(period["value"]) * DAYS.get(period.get("unit"), 0)
    return days if 0 < days <= 7300 else None


def criteria(notice: dict, lots: int) -> list[dict]:
    kinds = first_lot(notice, "award-criterion-type-lot", lots)
    weights = first_lot(notice, "award-criterion-number-lot", lots)
    names = first_lot(notice, "award-criterion-name-lot", lots)
    if not kinds or len(kinds) != len(weights):
        return []
    names = names if len(names) == len(kinds) else [CRITERIA.get(kind, "Inne") for kind in kinds]
    found = [
        {"kind": kind, "name": (clean(str(name)) or "")[:120], "weight": number(weight)}
        for kind, name, weight in zip(kinds, names, weights, strict=True)
    ]
    total = sum(item["weight"] or 0 for item in found)
    return found if abs(total - 100) < 1 else []


def conditions(notice: dict) -> list[dict]:
    kinds = values(notice, "selection-criterion-lot")
    texts = values(notice, "selection-criterion-description-lot")
    if not kinds or len(kinds) != len(texts):
        return []
    found: dict[str, list[str]] = {}
    for code, text in zip(kinds, texts, strict=True):
        kind = next((name for start, name in CONDITIONS.items() if code.startswith(start)), "other")
        text = clean(str(text))
        if text and text not in found.setdefault(kind, []):
            found[kind].append(text)
    return [
        {"kind": kind, "needed": True, "text": shorten(" ".join(found[kind]), CONDITION_LENGTH)}
        for kind in (*CONDITIONS.values(), "other")
        if found.get(kind)
    ]


def price_share(found: list[dict]) -> float | None:
    prices = [item["weight"] for item in found if item["kind"] in ("price", "cost")]
    return sum(prices) if prices else None


def parse_tender(
    notice: dict, find_buyer: FindBuyer
) -> tuple[Tender, list[TenderPart], Terms, Change | None] | None:
    identifier = procedure(notice)
    lots = values(notice, "identifier-lot")
    numbers = [lot_number(lot) for lot in lots]
    if identifier is None or not lots or None in numbers or len(set(numbers)) != len(lots):
        return None
    size = len(lots)
    main_cpv = first(notice, "main-classification-proc")
    weights = criteria(notice, size)
    required = by_lot(notice, "guarantee-required-lot", size)
    deposit = {"true": True, "false": False}.get(required[0]) if len(set(required)) == 1 else None
    if "true" in required:
        deposit = True
    guarantees = by_lot(notice, "guarantee-required-description-lot", size)
    columns = zip(
        numbers,
        by_lot(notice, "title-lot", size),
        by_lot(notice, "main-classification-lot", size),
        by_lot(notice, "estimated-value-lot", size),
        by_lot(notice, "estimated-value-cur-lot", size),
        by_lot(notice, "contract-duration-period-lot", size),
        guarantees,
        strict=True,
    )
    same_text = size > 1 and len(set(map(str, guarantees))) == 1
    shared = deposits(clean(str(guarantees[0])) or "", size) if same_text and guarantees[0] else {}
    title = first(notice, "title-proc") or first(notice, "title-lot") or ""
    buyer_id, name = buyer(notice, find_buyer)
    parts = [
        TenderPart(
            identifier,
            lot,
            (clean(str(about)) or "")[:DESCRIPTION_LENGTH] if about and size > 1 else None,
            cpv or main_cpv,
            number(value) if currency == "PLN" else None,
            duration(period),
            price_share(weights),
            shared.get(lot)
            if same_text
            else deposits(clean(str(guarantee)) or "", 1).get(1)
            if guarantee
            else None,
        )
        for lot, about, cpv, value, currency, period, guarantee in columns
    ]
    needed = conditions(notice)
    ends = deadline(notice)
    tender = Tender(
        identifier,
        identifier,
        notice["publication-number"],
        title,
        KINDS.get(first(notice, "contract-nature") or "", "Services"),
        first(notice, "procedure-type"),
        main_cpv,
        buyer_id,
        name,
        first(notice, "buyer-legal-type"),
        first(notice, "buyer-city"),
        province(notice),
        published(notice),
        ends,
        size,
        True if values(notice, "eu-funds-programme-lot") else None,
        deposit,
        None,
        True if needed else None,
        "TED",
        first_deadline=ends,
    )
    change = (
        Change(identifier, published(notice), ends)
        if notice.get("change-notice-version-identifier")
        else None
    )
    return tender, parts, Terms(identifier, needed, weights), change


def offers_by_lot(notice: dict, statuses: list[str]) -> list[int | None]:
    counts = [
        int(value)
        for code, value in zip(
            values(notice, "received-submissions-type-code"),
            values(notice, "received-submissions-type-val"),
            strict=False,
        )
        if code == "tenders" and str(value).isdigit() and int(value) < 32000
    ]
    if len(counts) == len(statuses):
        return counts
    if len(counts) == statuses.count("selec-w"):
        known = iter(counts)
        return [next(known) if status == "selec-w" else None for status in statuses]
    return [None] * len(statuses)


def parse_results(notice: dict, find_buyer: FindBuyer) -> list[Result]:
    identifier = procedure(notice)
    lots = values(notice, "result-lot-identifier")
    statuses = values(notice, "winner-selection-status")
    if identifier is None or len(lots) != len(statuses):
        return []
    every_lot = values(notice, "identifier-lot")
    codes = dict(
        zip(every_lot, by_lot(notice, "main-classification-lot", len(every_lot)), strict=True)
    )
    main_cpv = first(notice, "main-classification-proc")
    buyer_id = buyer(notice, find_buyer)[0]
    results = {}
    for lot, status, offers in zip(lots, statuses, offers_by_lot(notice, statuses), strict=True):
        part = lot_number(lot)
        if part is None or status == "open-nw":
            continue
        results[part] = Result(
            identifier,
            part,
            published(notice),
            KINDS.get(first(notice, "contract-nature") or "", "Services"),
            codes.get(lot) or main_cpv,
            buyer_id,
            province(notice),
            status == "clos-nw",
            None,
            offers,
            *[None] * 6,
        )
    return list(results.values())
