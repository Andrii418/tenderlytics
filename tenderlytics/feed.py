import re
from datetime import datetime
from email.utils import format_datetime
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

from .names import INDUSTRIES, KINDS, PROVINCES

WARSAW = ZoneInfo("Europe/Warsaw")
MINUTES = 720
NOT_ALLOWED = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def add(parent: ElementTree.Element, name: str, text: str, **attributes: str) -> None:
    ElementTree.SubElement(parent, name, attributes).text = NOT_ALLOWED.sub("", text)


def feed_title(q: str, industry: str | None, province: str | None, kind: str | None) -> str:
    chosen = [q, INDUSTRIES.get(industry), PROVINCES.get(province), KINDS.get(kind)]
    return "Tenderlytics: " + (", ".join(filter(None, chosen)) or "nowe przetargi")


def describe(tender: dict) -> str:
    deadline: datetime = tender["deadline"].astimezone(WARSAW)
    return (
        f"{tender['buyer']}{', ' + tender['city'] if tender['city'] else ''}. "
        f"Szansa na najwyżej 2 oferty: {tender['chance']:.0%}. "
        f"Termin składania ofert: {deadline:%d.%m.%Y, %H:%M}."
    )


def build_feed(site: str, title: str, tenders: list[dict]) -> bytes:
    root = ElementTree.Element("rss", version="2.0")
    channel = ElementTree.SubElement(root, "channel")
    add(channel, "title", title)
    add(channel, "link", site)
    add(channel, "description", "Otwarte przetargi z prognozą konkurencji")
    add(channel, "language", "pl")
    add(channel, "ttl", str(MINUTES))
    for tender in tenders:
        item = ElementTree.SubElement(channel, "item")
        add(item, "title", f"{tender['chance']:.0%}: {tender['title']}")
        add(item, "link", f"{site}?tender={tender['id']}")
        add(item, "guid", tender["id"], isPermaLink="false")
        add(item, "pubDate", format_datetime(tender["published"]))
        add(item, "description", describe(tender))
    return ElementTree.tostring(root, encoding="utf-8", xml_declaration=True)
