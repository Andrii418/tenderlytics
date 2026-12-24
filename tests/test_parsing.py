import pytest

from tenderlytics.parsing import (
    amount,
    clean,
    conditions,
    cpv_code,
    deposits,
    duration,
    national_id,
    parse_change,
    parse_results,
    parse_tender,
    parse_terms,
    price_weight,
    required_amount,
    to_text,
    yes,
)

TENDER_ID = "26457ddb-3bb1-4ada-a5a0-9270693c92d4"


def notice(body: str, **changes) -> dict:
    return {
        "objectId": "08df5f25-750f-f1ae-2a2b-3b0001daa5ce",
        "tenderId": f"ocds-148610-{TENDER_ID}",
        "bzpNumber": "2026/BZP 00000001",
        "orderObject": "Remont  szkoły",
        "orderType": "Works",
        "tenderType": "1.1.1",
        "cpvCode": "45000000-7 (Roboty budowlane)",
        "organizationId": "300",
        "organizationName": "Gmina Testowa",
        "organizationCity": "Testowo",
        "organizationProvince": "PL12",
        "publicationDate": "2026-06-01T08:00:00Z",
        "submittingOffersDate": "2026-06-20T08:00:00Z",
        "htmlBody": body,
    } | changes


TENDER = """
<style>p { color: red }</style>
<h2>SEKCJA I - ZAMAWIAJĄCY</h2> 1.7.) Przedmiot działalności zamawiającego: Edukacja
<h2>SEKCJA II – INFORMACJE</h2> 2.14.) Czy zamówienie dotyczy projektu ze środków Unii: Tak
<h2>SEKCJA IV – PRZEDMIOT ZAMÓWIENIA</h2> 4.1.9.) Liczba części: 2
<p>Część 1</p> 4.2.2.) Krótki opis przedmiotu zamówienia <b>Wymiana okien</b>
4.2.5.) Wartość części: 56&nbsp;102,61 PLN 4.2.6.) Główny kod CPV: 45421130-4 - Drzwi i okna
4.2.10.) Okres realizacji zamówienia albo umowy ramowej: 2 miesiące
Kryterium 1 4.3.5.) Nazwa kryterium: Cena 4.3.6.) Waga: 60
Kryterium 2 4.3.5.) Nazwa kryterium: Gwarancja 4.3.6.) Waga: 40
<p>Część 2</p> 4.2.2.) Krótki opis przedmiotu zamówienia Malowanie 4.2.10.) Okres realizacji: 30 dni
<h2>SEKCJA V - KWALIFIKACJA</h2> 5.3.) Warunki udziału w postępowaniu: Tak
<h2>SEKCJA VI - WARUNKI ZAMÓWIENIA</h2> 6.4.) Zamawiający wymaga wadium: Nie
6.5.) Zamawiający wymaga zabezpieczenia: Tak <h2>SEKCJA VII - UMOWA</h2>
"""

RESULT = """
SEKCJA IV – PRZEDMIOT ZAMÓWIENIA 4.3.) Łączna wartość poszczególnych części: 90000,00 PLN
Część 1 4.5.1.) Krótki opis Okna 4.5.3.) Główny kod CPV: 45421130-4 - Okna
4.5.5.) Wartość części: 60000,00 PLN
Część 2 4.5.1.) Krótki opis Malowanie 4.5.3.) Główny kod CPV: 45442100-8 - Malowanie
SEKCJA V ZAKOŃCZENIE POSTĘPOWANIA Część 1
SEKCJA V ZAKOŃCZENIE POSTĘPOWANIA (dla części 1)
5.1.) Postępowanie zakończyło się zawarciem umowy albo unieważnieniem: zawarciem umowy
SEKCJA VI OFERTY (dla części 1) 6.1.) Liczba otrzymanych ofert lub wniosków: 3
6.1.3.) Liczba otrzymanych od MŚP: 2 6.1.6.) Liczba ofert odrzuconych: 1
6.2.) Cena z najniższą ceną: 50000 PLN 6.3.) Cena z najwyższą ceną: 71 500,50 PLN
6.4.) Cena oferty wykonawcy: 50000 PLN
Część 2 SEKCJA V ZAKOŃCZENIE POSTĘPOWANIA (dla części 2)
5.1.) Postępowanie zakończyło się zawarciem umowy albo unieważnieniem: unieważnieniem
5.2.) Podstawa prawna unieważnienia postępowania: art. 255 pkt 1 ustawy
"""


def test_tender_with_two_parts():
    tender, parts = parse_tender(notice(TENDER))
    assert tender.id == TENDER_ID
    assert tender.title == "Remont szkoły"
    assert (tender.cpv, tender.buyer_id, tender.buyer_sector) == ("45000000", 300, "Edukacja")
    assert (tender.parts, tender.eu_funded, tender.conditions) == (2, True, True)
    assert (tender.deposit, tender.security) == (False, True)

    windows, painting = parts
    assert windows.description == "Wymiana okien"
    assert (windows.cpv, windows.value) == ("45421130", 56102.61)
    assert (windows.duration, windows.price_weight) == (60, 60)
    assert (painting.part, painting.cpv, painting.duration) == (2, "45000000", 30)


def test_tender_without_parts_is_a_single_part():
    _, parts = parse_tender(notice("SEKCJA IV – PRZEDMIOT 4.2.2.) Krótki opis Dostawa mebli"))
    assert [part.part for part in parts] == [1]


def test_results_are_read_for_every_part():
    first, second = parse_results(notice(RESULT))
    assert (first.part, first.cancelled, first.offers) == (1, False, 3)
    assert (first.small_company_offers, first.rejected_offers) == (2, 1)
    assert (first.lowest, first.highest, first.winning) == (50000, 71500.5, 50000)
    assert (first.cpv, first.value) == ("45421130", 60000)
    assert (second.part, second.cpv, second.cancelled) == (2, "45442100", True)


def test_cancelled_because_nobody_applied_means_zero_offers():
    _, second = parse_results(notice(RESULT))
    assert (second.cancel_reason, second.offers) == (1, 0)


def test_no_company_names_are_kept():
    body = RESULT + "7.3.1) Nazwa (firma) wykonawcy: Jan Przykładowy Usługi Remontowe"
    assert "Przykładowy" not in str(parse_results(notice(body)))


def test_notice_without_a_tender_id_is_skipped():
    assert parse_tender(notice(TENDER, tenderId=None)) is None
    assert parse_results(notice(RESULT, tenderId="")) == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("6.2.) Cena: 168440 PLN", 168440),
        ("6.2.) Cena: 1 232 950,52 PLN", 1232950.52),
        ("6.2.) Cena: 5000 EUR", None),
        ("6.2.) Cena: 0 PLN", None),
        ("6.3.) Cena: 10 PLN", None),
    ],
)
def test_amounts(text, expected):
    assert amount(text, "6.2") == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [("30 dni", 30), ("12 miesięcy", 360), ("od 2026-01-01 do 2026-12-31", None), (None, None)],
)
def test_durations(text, expected):
    assert duration(text) == expected


@pytest.mark.parametrize(
    ("text", "found"),
    [
        (" Gmina \n Sokółka, ", "Gmina Sokółka"),
        (",, Budowa drogi” w Krakowie", "„Budowa drogi” w Krakowie"),
        ("zadanie pn.:,,Szkoła''", "zadanie pn.:„Szkoła''"),
        ("beton, żwir,, piasek", "beton, żwir,, piasek"),
        (" ,; ", None),
        (None, None),
    ],
)
def test_untidy_text_is_cleaned(text, found):
    assert clean(text) == found


def test_small_helpers():
    assert to_text("<style>x</style><b>Zażółć</b>&nbsp; gęślą") == "Zażółć gęślą"
    assert cpv_code("90910000-9 (Usługi sprzątania)") == "90910000"
    assert yes("6.4.) Zamawiający wymaga wadium: Tak 6.5.) Inne: Nie", "6.4") is True
    assert yes("6.4.) Zamawiający wymaga wadium: być może", "6.4") is None
    assert price_weight("Kryterium 1 4.3.5.) Nazwa: Jakość 4.3.6.) Waga: 40") is None


@pytest.mark.parametrize(
    ("text", "parts", "found"),
    [
        ("wadium w wysokości: 6.000,00 PLN (słownie: sześć tysięcy)", 1, {1: 6000}),
        ("wadium w kwocie 5 800 zł do 20 stycznia 2027 r.", 1, {1: 5800}),
        ("Część 1 – 2 000 zł (dwa tysiące), Część 2 – 1.500,50 zł", 2, {1: 2000, 2: 1500}),
        ("Zadanie nr 2 - 900 zł", 3, {2: 900}),
        ("Wadium w wysokości 1% ceny", 1, {}),
    ],
)
def test_deposits(text, parts, found):
    assert deposits(text, parts) == found


def test_required_amount_is_the_largest_one():
    text = "ubezpieczenie 100 000zł, robota za 1.250.000,00 zł oraz obrót 1,5 mln zł w 2026 r."
    assert required_amount(text) == 1_500_000
    assert required_amount("Art. 109 ust. 1 pkt 4, 5000 sztuk") is None


def test_conditions_are_split_by_kind():
    text = (
        "Wykonawca musi spełnić: 1) zdolności do występowania w obrocie gospodarczym: "
        "Zamawiający nie stawia warunku w tym zakresie. 2) sytuacji ekonomicznej lub finansowej: "
        "ubezpieczenie na 100 000 zł. 3) zdolności technicznej lub zawodowej: dwie takie usługi."
    )
    assert conditions(text) == [
        {"kind": "register", "needed": False, "text": ""},
        {"kind": "finance", "needed": True, "text": "ubezpieczenie na 100 000 zł"},
        {"kind": "experience", "needed": True, "text": "dwie takie usługi"},
    ]
    assert conditions("Zamawiający nie stawia warunków.") == []
    assert [item["kind"] for item in conditions("Koncesja na ochronę osób")] == ["other"]


def test_first_deadline_comes_from_the_text():
    body = TENDER + "SEKCJA VIII 8.1.) Termin składania ofert: 2026-06-15 10:00 8.2.) Miejsce"
    tender = parse_tender(notice(body))[0]
    assert tender.first_deadline.isoformat() == "2026-06-15T10:00:00+02:00"
    assert tender.deadline == "2026-06-20T08:00:00Z"


def test_terms_hold_the_criteria_of_the_first_part():
    terms = parse_terms(notice(TENDER))
    assert terms.criteria == [
        {"name": "Cena", "weight": 60},
        {"name": "Gwarancja", "weight": 40},
    ]


CHANGE = """
SEKCJA III ZMIANA OGŁOSZENIA 3.1.) Nazwa zmienianego ogłoszenia: Ogłoszenie o zamówieniu
3.2.) Numer: 1 3.4.) Identyfikator sekcji: SEKCJA VIII - PROCEDURA
3.4.1.) Opis zmiany, w tym tekst, który należy dodać lub zmienić: 8.1. Termin składania ofert
Przed zmianą: 2026-12-30 15:00 Po zmianie: 2027-01-05 10:00
"""


def test_changed_deadline():
    change = parse_change(notice(CHANGE))
    assert change.tender_id == TENDER_ID
    assert change.deadline.isoformat() == "2027-01-05T10:00:00+01:00"
    assert parse_change(notice(CHANGE.split("3.4.1")[0])).deadline is None
    result = CHANGE.replace("Ogłoszenie o zamówieniu", "Ogłoszenie o wyniku postępowania")
    assert parse_change(notice(result)) is None


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("REGON: 000319150, NIP: 5261673166", "5261673166"),
        ("526-167-31-66", "5261673166"),
        ("REGON 016387044", "016387044"),
        ("brak", None),
    ],
)
def test_national_id(text, found):
    assert national_id(text) == found
