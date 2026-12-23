import html
import re
from typing import NamedTuple

TAGS = re.compile(r"(?s)<style.*?</style>|<[^>]+>")
SPACES = re.compile(r"\s+")
NEXT_FIELD = r"(?=\s\d{1,2}\.\d{1,2}(?:\.\d{1,2})?\.?\)|\sSEKCJA |\sCzęść \d+ |\sKryterium \d+ |$)"
AMOUNT = re.compile(r"(\d[\d\s]*(?:[.,]\d+)?)\s*(PLN|EUR|USD)")
DURATION = re.compile(r"(\d+)\s*(dni|dzień|tygod|miesi|lat|rok)")
DAYS = {"dni": 1, "dzień": 1, "tygod": 7, "miesi": 30, "lat": 365, "rok": 365}
DESCRIPTION_LENGTH = 300
MAX_AMOUNT = 1e11
NO_OFFERS = 1


class Tender(NamedTuple):
    id: str
    notice_id: str
    number: str
    title: str
    kind: str
    procedure: str | None
    cpv: str | None
    buyer_id: int | None
    buyer: str
    buyer_sector: str | None
    city: str | None
    province: str | None
    published: str
    deadline: str | None
    parts: int
    eu_funded: bool | None
    deposit: bool | None
    security: bool | None
    conditions: bool | None


class TenderPart(NamedTuple):
    tender_id: str
    part: int
    description: str | None
    cpv: str | None
    value: float | None
    duration: int | None
    price_weight: float | None


class Result(NamedTuple):
    tender_id: str
    part: int
    published: str
    kind: str
    cpv: str | None
    buyer_id: int | None
    province: str | None
    cancelled: bool
    cancel_reason: int | None
    offers: int | None
    small_company_offers: int | None
    rejected_offers: int | None
    value: float | None
    lowest: float | None
    highest: float | None
    winning: float | None


def to_text(body: str) -> str:
    return SPACES.sub(" ", html.unescape(TAGS.sub(" ", body))).strip()


def field(text: str, number: str) -> str | None:
    match = re.search(rf"(?:^|\s){re.escape(number)}\.?\)\s*(.*?){NEXT_FIELD}", text)
    return match[1].strip() if match else None


def answer(text: str, number: str) -> str | None:
    value = field(text, number)
    if value is None:
        return None
    return value.rpartition(":")[2].strip() or None


def yes(text: str, number: str) -> bool | None:
    return {"Tak": True, "Nie": False}.get(answer(text, number) or "")


def count(text: str, number: str) -> int | None:
    value = answer(text, number)
    return int(value) if value and value.isdigit() and int(value) < 32000 else None


def amount(text: str, number: str) -> float | None:
    match = AMOUNT.search(field(text, number) or "")
    if not match or match[2] != "PLN":
        return None
    value = float(re.sub(r"\s", "", match[1]).replace(",", "."))
    return value if 0 < value < MAX_AMOUNT else None


def cpv_code(text: str | None) -> str | None:
    match = re.search(r"\b(\d{8})-\d", text or "")
    return match[1] if match else None


def duration(text: str | None) -> int | None:
    match = DURATION.search(text or "")
    days = int(match[1]) * DAYS[match[2]] if match else 0
    return days if 0 < days <= 7300 else None


def price_weight(part: str) -> float | None:
    for criterion in re.split(r"Kryterium \d+ ", part)[1:]:
        name = (answer(criterion, "4.3.5") or "").lower()
        weight = re.match(r"\d+(?:[.,]\d+)?", answer(criterion, "4.3.6") or "")
        if weight and ("cena" in name or "koszt" in name):
            value = float(weight[0].replace(",", "."))
            return value if value <= 100 else None
    return None


def cancel_reason(text: str) -> int | None:
    match = re.search(r"art\. ?255 pkt (\d)", field(text, "5.2") or "")
    return int(match[1]) if match else None


def section(text: str, start: str, end: str) -> str:
    begin = text.find(start)
    if begin < 0:
        return ""
    finish = text.find(end, begin + len(start))
    return text[begin : finish if finish > 0 else len(text)]


def split_parts(text: str, first_field: str) -> dict[int, str]:
    pieces = re.split(rf"\sCzęść (\d+) (?={re.escape(first_field)}\.\))", text)
    if len(pieces) == 1:
        return {1: text}
    return {int(number): body for number, body in zip(pieces[1::2], pieces[2::2], strict=True)}


def tender_id(notice: dict) -> str | None:
    match = re.search(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$", notice["tenderId"] or "")
    return match[0] if match else None


def buyer_id(notice: dict) -> int | None:
    value = str(notice.get("organizationId") or "")
    return int(value) if value.isdigit() else None


def clean(value: str | None) -> str | None:
    return SPACES.sub(" ", value).replace("\0", "").strip() or None if value else None


def parse_tender(notice: dict) -> tuple[Tender, list[TenderPart]] | None:
    identifier = tender_id(notice)
    if identifier is None:
        return None
    text = to_text(notice["htmlBody"])
    subject = section(text, "SEKCJA IV ", " SEKCJA V ")
    terms = section(text, "SEKCJA VI ", " SEKCJA VII ")
    main_cpv = cpv_code(notice["cpvCode"])
    parts = [
        TenderPart(
            identifier,
            number,
            (clean(field(body, "4.2.2")) or "").removeprefix("Krótki opis przedmiotu zamówienia ")[
                :DESCRIPTION_LENGTH
            ]
            or None,
            cpv_code(field(body, "4.2.6")) or main_cpv,
            amount(body, "4.2.5"),
            duration(field(body, "4.2.10")),
            price_weight(body),
        )
        for number, body in split_parts(subject, "4.2.2").items()
    ]
    tender = Tender(
        identifier,
        notice["objectId"],
        notice["bzpNumber"],
        clean(notice["orderObject"]) or "",
        notice["orderType"],
        notice["tenderType"],
        main_cpv,
        buyer_id(notice),
        clean(notice["organizationName"]) or "",
        answer(text, "1.7"),
        clean(notice["organizationCity"]),
        notice["organizationProvince"],
        notice["publicationDate"],
        notice["submittingOffersDate"],
        len(parts),
        yes(text, "2.14"),
        yes(terms, "6.4"),
        yes(terms, "6.5"),
        yes(section(text, "SEKCJA V ", " SEKCJA VI "), "5.3"),
    )
    return tender, parts


def parse_results(notice: dict) -> list[Result]:
    identifier = tender_id(notice)
    if identifier is None:
        return []
    text = to_text(notice["htmlBody"])
    subject = split_parts(section(text, "SEKCJA IV ", " SEKCJA V "), "4.5.1")
    pieces = re.split(r"SEKCJA V ZAKOŃCZENIE POSTĘPOWANIA \(dla części (\d+)\)", text)
    if len(pieces) == 1:
        outcomes = {1: section(text, "SEKCJA V ", " SEKCJA VIII ")}
    else:
        outcomes = {int(n): body for n, body in zip(pieces[1::2], pieces[2::2], strict=True)}
    results = []
    for number, body in outcomes.items():
        about = subject.get(number, "")
        reason = cancel_reason(body)
        offers = count(body, "6.1")
        results.append(
            Result(
                identifier,
                number,
                notice["publicationDate"],
                notice["orderType"],
                cpv_code(field(about, "4.5.3")) or cpv_code(notice["cpvCode"]),
                buyer_id(notice),
                notice["organizationProvince"],
                "unieważnieni" in (answer(body, "5.1") or "").lower(),
                reason,
                0 if offers is None and reason == NO_OFFERS else offers,
                count(body, "6.1.3"),
                count(body, "6.1.6"),
                amount(about, "4.5.5") or (amount(text, "4.3") if len(outcomes) == 1 else None),
                amount(body, "6.2"),
                amount(body, "6.3"),
                amount(body, "6.4"),
            )
        )
    return results
