import html
import re
from datetime import datetime
from typing import NamedTuple
from zoneinfo import ZoneInfo

TAGS = re.compile(r"(?s)<style.*?</style>|<[^>]+>")
SPACES = re.compile(r"\s+")
QUOTE = re.compile(r"(?<!\w),,\s*(?=\w)")
NEXT_FIELD = r"(?=\s\d{1,2}\.\d{1,2}(?:\.\d{1,2})?\.?\)|\sSEKCJA |\sCzęść \d+ |\sKryterium \d+ |$)"
AMOUNT = re.compile(r"(\d[\d\s]*(?:[.,]\d+)?)\s*(PLN|EUR|USD)")
DURATION = re.compile(r"(\d+)\s*(dni|dzień|tygod|miesi|lat|rok)")
DAYS = {"dni": 1, "dzień": 1, "tygod": 7, "miesi": 30, "lat": 365, "rok": 365}
DESCRIPTION_LENGTH = 300
MAX_AMOUNT = 1e11
NO_OFFERS = 1
WARSAW = ZoneInfo("Europe/Warsaw")
DEPOSIT = r"(\d{1,3}(?:[ .]\d{3})+|\d+)(?:,\d{1,2})?\s*(?:zł|PLN)"
REQUIRED = re.compile(r"(?<![\d.,])(\d{1,3}(?:[ .]\d{3})+|\d{4,})(?:,\d{1,2})?\s*(?:zł|PLN)")
MILLIONS = re.compile(r"(\d+(?:,\d+)?)\s*mln\s*(?:zł|PLN)")
PART_DEPOSIT = re.compile(
    rf"(?i:część|częśc|cześć|części|zadanie|zadania|pakiet)\s*(?:nr\s*)?(\d+)\b.{{0,160}}?{DEPOSIT}"
)
NEW_DEADLINE = re.compile(
    r"8\.1\.?\)? Termin składania ofert Przed zmianą: (\d{4}-\d\d-\d\d \d\d:\d\d) "
    r"Po zmianie: (\d{4}-\d\d-\d\d \d\d:\d\d)"
)
FIRST_DEADLINE = re.compile(r" 8\.1\.?\) Termin składania ofert: (\d{4}-\d\d-\d\d \d\d:\d\d)")
CONDITIONS = {
    "register": r"zdolnoś\w+ do występowania w obrocie gospodarczym",
    "licence": r"uprawnie\w+ do prowadzenia określonej działalności",
    "finance": r"sytuacj\w+ ekonomiczn\w+ lub finansow\w+",
    "experience": r"zdolnoś\w+ techniczn\w+ lub zawodow\w+",
}
NO_CONDITION = re.compile(
    r"(?i)\bnie (?:\w+ ){0,2}?(?:stawia|określa|wymaga|precyzuje|formułuje|ustala|wyznacza|dotyczy)"
    r"|\bbrak (?:warunk|wymaga)"
)
CONDITION_LENGTH = 700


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
    deadline: str | datetime | None
    parts: int
    eu_funded: bool | None
    deposit: bool | None
    security: bool | None
    conditions: bool | None
    source: str = "BZP"
    required_amount: float | None = None
    first_deadline: datetime | None = None


class TenderPart(NamedTuple):
    tender_id: str
    part: int
    description: str | None
    cpv: str | None
    value: float | None
    duration: int | None
    price_weight: float | None
    deposit: float | None


class Buyer(NamedTuple):
    id: int
    national_id: str
    name: str


class Change(NamedTuple):
    tender_id: str
    published: str
    deadline: datetime | None


class Terms(NamedTuple):
    tender_id: str
    conditions: list[dict]
    criteria: list[dict]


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


def criteria(part: str) -> list[dict]:
    found = []
    for criterion in re.split(r"Kryterium \d+ ", part)[1:]:
        name = clean(answer(criterion, "4.3.5"))
        weight = re.match(r"\d+(?:[.,]\d+)?", answer(criterion, "4.3.6") or "")
        if name and weight:
            found.append({"name": name[:120], "weight": float(weight[0].replace(",", "."))})
    return found


def deposits(text: str, parts: int) -> dict[int, float]:
    if parts > 1:
        found = {int(number): value for number, value in PART_DEPOSIT.findall(text)}
    else:
        match = re.search(DEPOSIT, text)
        found = {1: match[1]} if match else {}
    amounts = {number: float(re.sub(r"[ .]", "", value)) for number, value in found.items()}
    return {number: value for number, value in amounts.items() if 0 < value < MAX_AMOUNT}


def required_amount(text: str) -> float | None:
    amounts = [float(re.sub(r"[ .]", "", value)) for value in REQUIRED.findall(text)]
    amounts += [float(value.replace(",", ".")) * 1e6 for value in MILLIONS.findall(text)]
    return max((value for value in amounts if 1000 <= value < MAX_AMOUNT), default=None)


def shorten(text: str, length: int) -> str:
    return text if len(text) <= length else text[:length].rpartition(" ")[0] + "…"


def conditions(text: str) -> list[dict]:
    places = sorted(
        (match.start(), match.end(), kind)
        for kind, pattern in CONDITIONS.items()
        if (match := re.search(rf"(?i){pattern}", text))
    )
    found = []
    for index, (_, start, kind) in enumerate(places):
        end = places[index + 1][0] if index + 1 < len(places) else len(text)
        body = re.sub(r"[\s,;:.–-]*(?:\(?\d+[).]*|[a-z]\))?\s*$", "", text[start:end])
        body = re.sub(
            r"(?i)^[\s:;.,–-]*(?:lub zawodowej,?)?(?: gospodarczej lub zawodowej)?"
            r"(?:,? o ile wynika to z odrębnych przepisów)?[\s:;.,–-]*",
            "",
            body,
        )
        needed = bool(body) and not (NO_CONDITION.search(body[:220]))
        found.append(
            {
                "kind": kind,
                "needed": needed,
                "text": shorten(body, CONDITION_LENGTH) if needed else "",
            }
        )
    if not found and text and not NO_CONDITION.search(text[:300]):
        found = [{"kind": "other", "needed": True, "text": shorten(text, CONDITION_LENGTH)}]
    return found


def parse_terms(notice: dict) -> Terms | None:
    identifier = tender_id(notice)
    if identifier is None:
        return None
    text = to_text(notice["htmlBody"])
    first = split_parts(section(text, "SEKCJA IV ", " SEKCJA V "), "4.2.2").get(1, "")
    required = re.search(
        r" 5\.4\.?\) (?:Nazwa i opis warunków udziału w postępowaniu\.?:?)?(.*?)(?= 5\.5\.?\)|$)",
        section(text, "SEKCJA V ", " SEKCJA VI "),
    )
    return Terms(
        identifier,
        conditions(clean(required[1]) or "") if required else [],
        criteria(first),
    )


def warsaw_time(match: re.Match | None, group: int) -> datetime | None:
    return datetime.fromisoformat(match[group]).replace(tzinfo=WARSAW) if match else None


def parse_change(notice: dict) -> Change | None:
    identifier = tender_id(notice)
    text = to_text(notice["htmlBody"])
    if identifier is None or not (field(text, "3.1") or "").endswith("Ogłoszenie o zamówieniu"):
        return None
    return Change(identifier, notice["publicationDate"], warsaw_time(NEW_DEADLINE.search(text), 2))


def national_id(text: str | None) -> str | None:
    found = [re.sub(r"\D", "", number) for number in re.findall(r"\d[\d\s-]{7,}\d", text or "")]
    return next((number for number in found if len(number) == 10), found[0] if found else None)


def parse_buyer(notice: dict) -> Buyer | None:
    national = national_id(notice.get("organizationNationalId"))
    identifier = buyer_id(notice)
    name = clean(notice["organizationName"])
    return Buyer(identifier, national, name) if identifier and national and name else None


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
    text = SPACES.sub(" ", (value or "").replace("\0", ""))
    return QUOTE.sub("„", text).strip().rstrip(" ,;") or None


def parse_tender(notice: dict) -> tuple[Tender, list[TenderPart]] | None:
    identifier = tender_id(notice)
    if identifier is None:
        return None
    text = to_text(notice["htmlBody"])
    subject = section(text, "SEKCJA IV ", " SEKCJA V ")
    terms = section(text, "SEKCJA VI ", " SEKCJA VII ")
    main_cpv = cpv_code(notice["cpvCode"])
    pieces = split_parts(subject, "4.2.2")
    deposit = deposits(section(terms, " 6.4.1", " 6.5"), len(pieces))
    whole_value = amount(subject, "4.1.5") if len(pieces) == 1 else None
    qualification = section(text, "SEKCJA V ", " SEKCJA VI ")
    parts = [
        TenderPart(
            identifier,
            number,
            (clean(field(body, "4.2.2")) or "").removeprefix("Krótki opis przedmiotu zamówienia ")[
                :DESCRIPTION_LENGTH
            ]
            or None,
            cpv_code(field(body, "4.2.6")) or main_cpv,
            amount(body, "4.2.5") or whole_value,
            duration(field(body, "4.2.10")),
            price_weight(body),
            deposit.get(number),
        )
        for number, body in pieces.items()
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
        yes(qualification, "5.3"),
        required_amount=required_amount(qualification),
        first_deadline=warsaw_time(FIRST_DEADLINE.search(text), 1),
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
