import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv


load_dotenv()


BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "outputs"
RAW_OUTPUT_PATH = OUTPUT_DIR / "raw_schemes.md"
FINAL_OUTPUT_PATH = OUTPUT_DIR / "final_report.md"
INPUT_HISTORY_PATH = OUTPUT_DIR / "input_history.json"


GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
SERPER_API_KEY = os.getenv("SERPER_API_KEY", "").strip()

SERPER_URL = "https://google.serper.dev/search"
SERPER_TIMEOUT = 30
SERPER_MAX_RETRIES = 3
SERPER_RETRY_DELAY_SECONDS = 2
SERPER_TOP_RESULTS = 10

SCHEDULER_INTERVAL_HOURS = 24

TRUSTED_SITE_FILTERS = [
    "site:gov.in",
    "site:msme.gov.in",
    "site:pib.gov.in",
]


def ensure_directories() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def validate_env() -> List[str]:
    missing = []
    if not GEMINI_API_KEY:
        missing.append("GEMINI_API_KEY")
    if not SERPER_API_KEY:
        missing.append("SERPER_API_KEY")
    return missing
