"""Project-wide paths and constants shared by every pipeline stage."""

from datetime import timedelta, timezone
import os
from pathlib import Path

from dotenv import load_dotenv

# Read settings such as the scraper user-agent from a local .env file, if present.
load_dotenv()

# Project root is the folder above this package.
PROJ_ROOT = Path(__file__).resolve().parents[1]

# Data folders, following the Cookiecutter Data Science layout.
DATA_DIR = PROJ_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"  # articles exactly as downloaded
INTERIM_DATA_DIR = DATA_DIR / "interim"  # filtered and de-duplicated articles
PROCESSED_DATA_DIR = DATA_DIR / "processed"  # final crash records
EXTERNAL_DATA_DIR = DATA_DIR / "external"  # police figures and place-name gazetteer

# Files written by the collection stage.
COLLECTION_LOG = RAW_DATA_DIR / "collection_log.csv"  # one row per outlet-month fetch
ARTICLES_FILE = INTERIM_DATA_DIR / "articles.parquet"
CANDIDATES_FILE = INTERIM_DATA_DIR / "crash_candidates.parquet"

MODELS_DIR = PROJ_ROOT / "models"

REPORTS_DIR = PROJ_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

# Nepal Standard Time is UTC+5:45; all publication timestamps are converted to it.
NEPAL_TZ = timezone(timedelta(hours=5, minutes=45))

# Polite scraping: wait between requests and identify the scraper honestly.
REQUEST_DELAY_SECONDS = 2.0
USER_AGENT = os.getenv("CRASHNEWS_USER_AGENT", "crashnews-research/0.1")
HTTP_TIMEOUT_SECONDS = 60
HTTP_MAX_RETRIES = 5

# One seed for every random split and training run, so results can be repeated.
RANDOM_SEED = 42
