"""Settings from environment variables or a local .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

# Default: local database, your Linux user, no password
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql:///etl_quality_gates")
INCOMING_DIR = ROOT / "data" / "incoming"
ARCHIVE_DIR = ROOT / "data" / "archive"
