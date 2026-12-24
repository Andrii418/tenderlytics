import re
from datetime import UTC, datetime
from email.utils import format_datetime
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

from .names import INDUSTRIES, KINDS, PROVINCES, SOURCES

WARSAW = ZoneInfo("Europe/Warsaw")
MINUTES = 720
LINE_BYTES = 73
REMINDER_DAYS = 2
TEXTS = {
    "pl": {
        "new_tenders": "nowe przetargi",
        "about": "Otwarte przetargi z prognozą konkurencji",
        "chance": "Szansa na najwyżej 2 oferty",
        "deadline": "Termin składania ofert",
        "event": "Termin ofert",
        "calendar": "Moje przetargi",
    },
    "en": {
        "new_tenders": "new tenders",
        "about": "Open tenders with a forecast of the competition",
        "chance": "Chance of at most 2 offers",
        "deadline": "Deadline for offers",
        "event": "Offer deadline",
        "calendar": "My tenders",
    },
}
NOT_ALLOWED = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def add(parent: ElementTree.Element, name: str, text: str, **attributes: str) -> None:
    ElementTree.SubElement(parent, name, attributes).text = NOT_ALLOWED.sub("", text)


def feed_title(language: str, q: str, **filters: str | None) -> str:
    names = {"industry": INDUSTRIES, "province": PROVINCES, "kind": KINDS, "source": SOURCES}
    chosen = [names[key][value][language] for key, value in filters.items() if value in names[key]]
    return "Tenderlytics: " + (
        ", ".join(filter(None, [q, *chosen])) or TEXTS[language]["new_tenders"]
    )


def describe(tender: dict, language: str) -> str:
    deadline: datetime = tender["deadline"].astimezone(WARSAW)
    place = f"{tender['buyer']}{', ' + tender['city'] if tender['city'] else ''}. "
    if tender["chance"] is not None:
        place += f"{TEXTS[language]['chance']}: {tender['chance']:.0%}. "
    return f"{place}{TEXTS[language]['deadline']}: {deadline:%d.%m.%Y, %H:%M}."


def build_feed(site: str, title: str, tenders: list[dict], language: str) -> bytes:
    root = ElementTree.Element("rss", version="2.0")
    channel = ElementTree.SubElement(root, "channel")
    add(channel, "title", title)
    add(channel, "link", site)
    add(channel, "description", TEXTS[language]["about"])
    add(channel, "language", language)
    add(channel, "ttl", str(MINUTES))
    for tender in tenders:
        item = ElementTree.SubElement(channel, "item")
        add(item, "title", f"{tender['chance']:.0%}: {tender['title']}")
        add(item, "link", f"{site}?tender={tender['id']}")
        add(item, "guid", tender["id"], isPermaLink="false")
        add(item, "pubDate", format_datetime(tender["published"]))
        add(item, "description", describe(tender, language))
    return ElementTree.tostring(root, encoding="utf-8", xml_declaration=True)


def calendar_line(name: str, text: str) -> str:
    text = NOT_ALLOWED.sub("", text).replace("\\", "\\\\").replace("\n", "\\n")
    line = f"{name}:" + re.sub("([,;])", r"\\\1", text)
    pieces, piece = [], ""
    for letter in line:
        if len((piece + letter).encode()) > LINE_BYTES:
            pieces.append(piece)
            piece = ""
        piece += letter
    return "\r\n ".join([*pieces, piece])


def build_calendar(site: str, tenders: list[dict], language: str) -> bytes:
    text = TEXTS[language]
    now = datetime.now(UTC)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Tenderlytics//PL",
        calendar_line("X-WR-CALNAME", f"Tenderlytics: {text['calendar']}"),
        "REFRESH-INTERVAL;VALUE=DURATION:PT12H",
        "X-PUBLISHED-TTL:PT12H",
    ]
    for tender in tenders:
        if tender["deadline"] is None:
            continue
        link = f"{site}?tender={tender['id']}"
        lines += [
            "BEGIN:VEVENT",
            f"UID:{tender['id']}@tenderlytics",
            f"DTSTAMP:{now:%Y%m%dT%H%M%SZ}",
            f"DTSTART:{tender['deadline'].astimezone(UTC):%Y%m%dT%H%M%SZ}",
            calendar_line("SUMMARY", f"{text['event']}: {tender['title']}"),
            calendar_line("DESCRIPTION", f"{describe(tender, language)}\n{link}"),
            f"URL:{link}",
            "BEGIN:VALARM",
            "ACTION:DISPLAY",
            calendar_line("DESCRIPTION", f"{text['event']}: {tender['title']}"),
            f"TRIGGER:-P{REMINDER_DAYS}D",
            "END:VALARM",
            "END:VEVENT",
        ]
    return ("\r\n".join([*lines, "END:VCALENDAR"]) + "\r\n").encode()
