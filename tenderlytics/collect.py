import argparse
import logging
import time
from datetime import date, timedelta

import psycopg

from .bzp import NoticeBoard
from .database import (
    connect,
    create_schema,
    finished_days,
    mark_finished,
    save_results,
    save_tenders,
)
from .parsing import parse_results, parse_tender

TENDERS = "ContractNotice"
RESULTS = "TenderResultNotice"

log = logging.getLogger("collect")


def collect_day(db: psycopg.Connection, board: NoticeBoard, notice_type: str, day: date) -> int:
    notices, tenders, parts, results = 0, [], [], []
    for notice in board.day(notice_type, day):
        notices += 1
        if notice_type == RESULTS:
            results.extend(parse_results(notice))
        elif parsed := parse_tender(notice):
            tenders.append(parsed[0])
            parts.extend(parsed[1])
    save_tenders(db, tenders, parts)
    save_results(db, results)
    if day < date.today():
        mark_finished(db, notice_type, day, notices)
    db.commit()
    return notices


def collect(start: date, end: date) -> None:
    days = [end - timedelta(days=offset) for offset in range((end - start).days + 1)]
    with connect() as db, NoticeBoard() as board:
        create_schema(db)
        done = finished_days(db)
        jobs = [
            (notice_type, day)
            for day in days
            for notice_type in (TENDERS, RESULTS)
            if (notice_type, day) not in done
        ]
        started, total = time.monotonic(), 0
        for number, (notice_type, day) in enumerate(jobs, 1):
            notices = collect_day(db, board, notice_type, day)
            total += notices
            log.info(
                "%d/%d %s %s: %d notices, %d in total, %.0f s",
                number,
                len(jobs),
                day,
                notice_type,
                notices,
                total,
                time.monotonic() - started,
            )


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
