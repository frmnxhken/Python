"""Paths and defaults for the offline news-scorer / evaluation harness.

Nothing here places trades. Defaults mirror the Phase D EA inputs
(PatternBot.mq5 input group 11) so the deterministic baseline is comparable to
production. Override with environment variables where noted.
"""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BRAIN_DIR = Path(__file__).resolve().parent
DATA_DIR = BRAIN_DIR / "data"
CACHE_DIR = BRAIN_DIR / "cache"
PROMPTS_DIR = BRAIN_DIR / "prompts"

# On this machine Common\Files is three levels above the project root:
# ...\Terminal\Common\Files  vs  ...\Terminal\<profile>\MQL5\Scripts\Python
    try:
    _TERMINAL_COMMON_FILES = PROJECT_ROOT.parents[3] / "Common" / "Files"
except IndexError:
    # Shallow layout (VPS/Colab): /opt/patternbot or /content/research
    _TERMINAL_COMMON_FILES = PROJECT_ROOT / "data"
NEWS_CALENDAR_CSV = Path(
    os.environ.get("NEWS_CALENDAR_CSV", str(_TERMINAL_COMMON_FILES / "NewsCalendar.csv"))
)
M30_CSV = Path(os.environ.get("M30_CSV", str(PROJECT_ROOT / "research" / "data" / "XAUUSD_M30.csv")))
LABELS_CSV = Path(os.environ.get("NEWS_LABELS_CSV", str(DATA_DIR / "news_labels.csv")))

# Ollama (local on the 2 GB VPS). CPU-only, Q4 model, temperature 0.
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
# Canonical tag: instruct, Q4_K_M default, ~986 MB. The explicit
# qwen2.5:1.5b-instruct-q4_K_M tag also exists but the short tag is safest to pull.
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:1.5b")
OLLAMA_TIMEOUT = int(os.environ.get("OLLAMA_TIMEOUT", "120"))
PROMPT_VERSION = os.environ.get("NEWS_PROMPT_VERSION", "v1")

# Mirrors PatternBot.mq5 Phase D inputs.
NEWS_MIN_IMPACT = 2       # NewsMinImpact = 2 (high only)
NEWS_STRENGTH = 0.8       # NewsStrength
CURRENCY = "USD"          # XAUUSD -> USD calendar events

for _d in (DATA_DIR, CACHE_DIR):
    _d.mkdir(parents=True, exist_ok=True)
