import json
from datetime import datetime

from psycopg import Connection
from psycopg.types.json import Jsonb

from .config import MODELS_DIR


def created(report: dict | None) -> datetime:
    return datetime.fromisoformat((report or {}).get("created", "2000-01-01T00:00:00+00:00"))


def file_report() -> dict | None:
    path = MODELS_DIR / "report.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def current_report(db: Connection) -> dict | None:
    found = db.execute("SELECT report FROM models ORDER BY created DESC LIMIT 1").fetchone()
    return max(file_report(), found[0] if found else None, key=created)


def newer_model(db: Connection) -> bytes | None:
    found = db.execute(
        "SELECT file FROM models WHERE created > %s ORDER BY created DESC LIMIT 1",
        (created(file_report()),),
    ).fetchone()
    return found[0] if found else None


def store_model(db: Connection, file: bytes, report: dict) -> None:
    db.execute("DELETE FROM models")
    db.execute(
        "INSERT INTO models (created, file, report) VALUES (%s, %s, %s)",
        (created(report), file, Jsonb(report)),
    )
    db.commit()
