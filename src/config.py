"""Shared paths and settings. Values can be overridden in `.env` (see `.env.example`)."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

CURRICULUM_DIR = ROOT / "curriculum"
BANKS_DIR = ROOT / "content" / "question-banks"
SCHEMA_DIR = ROOT / "schema"
DATA_PATH = ROOT / os.getenv("DATA_PATH", "data/synthetic/attempts.csv")
MODEL_DIR = ROOT / os.getenv("MODEL_DIR", "models/")
READINESS_THRESHOLD = float(os.getenv("READINESS_THRESHOLD", "0.5"))

# First Monday of the demo term. Week N of the scheme of work starts
# TERM_START + 7 * (N - 1) days. Used by the synthetic generator and to
# work out which weeks have been taught by a given date.
TERM_START = date(2026, 9, 14)

# Mastery rule shared with the Flutter app (lib/logic/mastery.dart).
# Keep both in step until the weak-topic model replaces it.
MIN_ATTEMPTS_FOR_MASTERY = 3
MASTERED_AT = 0.75
DEVELOPING_AT = 0.5

ATTEMPT_MODES = ("weekly", "practice", "drill", "exam")
QUESTION_SOURCES = ("ai", "waec", "neco", "jamb", "teacher")
