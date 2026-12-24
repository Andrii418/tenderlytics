import argparse
import logging
import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta

import psycopg

from . import ted
from .bzp import NoticeBoard
from .database import (
    BuyerBook,
    connect,
    create_schema,
    finished_days,
    join_buyers,
    mark_finished,
    move_deadlines,
    read_buyers,
    save_buyers,
    save_changes,
    save_results,
    save_tenders,
    save_terms,
)
from .parsing import (
    Buyer,
    Change,
    Result,
    Tender,
    TenderPart,
    Terms,
    parse_buyer,
    parse_change,
    parse_results,
    parse_tender,
    parse_terms,
)

TENDERS = "ContractNotice"
RESULTS = "TenderResultNotice"
CHANGES = "NoticeUpdateNotice"
NATIONAL = (TENDERS, RESULTS, CHANGES)
EUROPEAN = (ted.TENDERS, ted.RESULTS)
TERMS_DAYS = 60

log = logging.getLogger("collect")


@dataclass
class Found:
    notices: int = 0
    tenders: list[Tender] = field(default_factory=list)
    parts: list[TenderPart] = field(default_factory=list)
    terms: list[Terms] = field(default_factory=list)
    changes: list[Change] = field(default_factory=list)
    results: list[Result] = field(default_factory=list)
    buyers: list[Buyer] = field(default_factory=list)


def read_national(notice_type: str, notices: Iterable[dict]) -> Found:
    found = Found()
    for notice in notices:
        found.notices += 1
        if buyer := parse_buyer(notice):
            found.buyers.append(buyer)
        if notice_type == RESULTS:
            found.results.extend(parse_results(notice))
        elif notice_type == CHANGES:
            if change := parse_change(notice):
                found.changes.append(change)
        elif parsed := parse_tender(notice):
            found.tenders.append(parsed[0])
            found.parts.extend(parsed[1])
            found.terms.append(parse_terms(notice))
    return found


def read_european(notice_type: str, notices: Iterable[dict], book: BuyerBook) -> Found:
    found = Found()
    for notice in notices:
        found.notices += 1
        if notice_type == ted.RESULTS:
            found.results.extend(ted.parse_results(notice, book.find))
        elif parsed := ted.parse_tender(notice, book.find):
            tender, parts, terms, change = parsed
            found.tenders.append(tender)
            found.parts.extend(parts)
            found.terms.append(terms)
            if change:
                found.changes.append(change)
    return found


def save(db: psycopg.Connection, found: Found, day: date) -> None:
    save_buyers(db, found.buyers)
    save_tenders(db, found.tenders, found.parts)
    save_changes(db, found.changes)
    save_results(db, found.results)
    if day >= date.today() - timedelta(days=TERMS_DAYS):
        save_terms(db, found.terms)


def collect(start: date, end: date, notice_types: tuple[str, ...] = (*NATIONAL, *EUROPEAN)) -> None:
    days = [end - timedelta(days=offset) for offset in range((end - start).days + 1)]
    with connect() as db, NoticeBoard() as national, ted.EuBoard() as european:
        create_schema(db)
        done = finished_days(db)
        jobs = [
            (notice_type, day)
            for day in days
            for notice_type in notice_types
            if (notice_type, day) not in done
        ]
        book = read_buyers(db)
        started, total = time.monotonic(), 0
        for number, (notice_type, day) in enumerate(jobs, 1):
            if notice_type in EUROPEAN:
                found = read_european(notice_type, european.day(notice_type, day), book)
            else:
                found = read_national(notice_type, national.day(notice_type, day))
                book.add(found.buyers)
            save(db, found, day)
            if day < date.today():
                mark_finished(db, notice_type, day, found.notices)
            db.commit()
            total += found.notices
            log.info(
                "%d/%d %s %s: %d notices, %d in total, %.0f s",
                number,
                len(jobs),
                day,
                notice_type,
                found.notices,
                total,
                time.monotonic() - started,
            )
        move_deadlines(db)
        join_buyers(db)


def main() -> None:
    parser = argparse.ArgumentParser(description="Download public tenders and their results")
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat, default=date.today())
    options = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    collect(options.start or options.end - timedelta(days=7), options.end)


if __name__ == "__main__":
    main()
