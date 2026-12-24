from datetime import date

import httpx
import pytest

from tenderlytics import bzp


@pytest.fixture(autouse=True)
def waits(monkeypatch):
    seconds = []
    monkeypatch.setattr(bzp.time, "sleep", seconds.append)
    monkeypatch.setattr(bzp, "PAGE_SIZE", 2)
    return seconds


def board(answer):
    return bzp.NoticeBoard(httpx.MockTransport(answer))


def test_pages_are_followed_until_the_last_one():
    notices = [{"objectId": str(number)} for number in range(5)]

    def answer(request):
        after = request.url.params.get("SearchAfter")
        start = int(after) + 1 if after else 0
        return httpx.Response(200, json=notices[start : start + 2])

    assert list(board(answer).day("ContractNotice", date(2026, 6, 1))) == notices


def test_only_the_chosen_day_is_requested():
    asked = {}

    def answer(request):
        asked.update(request.url.params)
        return httpx.Response(200, json=[])

    list(board(answer).day("ContractNotice", date(2026, 6, 1)))
    assert (asked["PublicationDateFrom"], asked["PublicationDateTo"]) == ("2026-06-01",) * 2


def test_requests_are_spaced_out(waits):
    client = board(lambda request: httpx.Response(200, json=[]))
    client.ask("GET", "https://example.test")
    client.ask("GET", "https://example.test")
    assert waits[0] == 0
    assert bzp.SECONDS_BETWEEN_REQUESTS - 0.5 < waits[1] <= bzp.SECONDS_BETWEEN_REQUESTS


def test_refusal_means_a_long_break(waits):
    answers = iter([httpx.Response(403), httpx.Response(200, json=[])])
    assert board(lambda request: next(answers)).ask("GET", "https://example.test") == []
    assert bzp.SECONDS_AFTER_REFUSAL in waits


def test_program_gives_up_when_it_is_still_refused():
    calls = []

    def answer(request):
        calls.append(request)
        return httpx.Response(403)

    with pytest.raises(httpx.HTTPStatusError):
        board(answer).ask("GET", "https://example.test")
    assert len(calls) == bzp.ATTEMPTS


def test_wrong_request_is_not_repeated():
    calls = []

    def answer(request):
        calls.append(request)
        return httpx.Response(400)

    with pytest.raises(httpx.HTTPStatusError):
        board(answer).ask("GET", "https://example.test")
    assert len(calls) == 1
