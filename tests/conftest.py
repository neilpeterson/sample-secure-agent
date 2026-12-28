"""Loads your settings, so that the tests run against your own deployment."""

import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).parents[1]
sys.path[:0] = [str(ROOT / "src" / "client"), str(ROOT / "scripts")]
load_dotenv(ROOT / ".env")
