import logging
import time
from collections.abc import Iterator
from datetime import date

import httpx

from .config import NOTICES_URL, PAGE_SIZE, USER_AGENT

ATTEMPTS = 4
SECONDS_BETWEEN_REQUESTS = 2.0
SECONDS_AFTER_REFUSAL = 180
REFUSED = {403, 429}

log = logging.getLogger("bzp")


class Board:
    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self.client = httpx.Client(
            timeout=90, headers={"User-Agent": USER_AGENT}, transport=transport
        )
        self.last_request = float("-inf")

    def __enter__(self) -> "Board":
        return self

    def __exit__(self, *error: object) -> None:
        self.client.close()

    def ask(self, method: str, url: str, **content: dict) -> object:
        for attempt in range(1, ATTEMPTS + 1):
            time.sleep(max(0.0, self.last_request + SECONDS_BETWEEN_REQUESTS - time.monotonic()))
            self.last_request = time.monotonic()
            try:
                response = self.client.request(method, url, **content)
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as error:
                status = error.response.status_code
                if attempt == ATTEMPTS or (status < 500 and status not in REFUSED):
                    raise
                wait = SECONDS_AFTER_REFUSAL if status in REFUSED else 5 * attempt
                log.warning("The server answered %d, waiting %d s", status, wait)
            except (httpx.TransportError, ValueError):
                if attempt == ATTEMPTS:
                    raise
                wait = 5 * attempt
            time.sleep(wait)
        raise AssertionError("unreachable")


class NoticeBoard(Board):
    def day(self, notice_type: str, day: date) -> Iterator[dict]:
        params = {
            "NoticeType": notice_type,
            "PublicationDateFrom": str(day),
            "PublicationDateTo": str(day),
            "PageSize": PAGE_SIZE,
        }
        while True:
            page = self.ask("GET", NOTICES_URL, params=params)
            yield from page
            if len(page) < PAGE_SIZE:
                return
            params["SearchAfter"] = page[-1]["objectId"]
