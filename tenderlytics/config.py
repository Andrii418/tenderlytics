import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"
DATABASE_URL = os.getenv(
    "TENDERLYTICS_DATABASE_URL", "postgresql://tenderlytics@127.0.0.1:5433/tenderlytics"
)
NOTICES_URL = "https://ezamowienia.gov.pl/mo-board/api/v1/notice"
USER_AGENT = "tenderlytics/0.1"
PAGE_SIZE = 500
