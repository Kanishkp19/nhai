"""All tunable constants for the DPR review assistant."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

OUT_DIR = ROOT / "out"
CACHE_DIR = ROOT / ".cache"
LLM_CACHE_DIR = CACHE_DIR / "llm"
DEFAULT_DB = OUT_DIR / "dpr.sqlite"
SEVERITY_POLICY = ROOT / "config" / "severity_policy.json"
SNIPPET_DIR = OUT_DIR / "snippets"

# ingest
HASH_CHUNK = 1 << 20
OCR_MIN_CHARS = 50
OCR_DPI = 200
OCR_MAX_PAGES_PER_DOC = 20
SNIPPET_DPI = 72
SNIPPET_PAD_PT = 40
ROW_Y_TOL = 3.0
COL_GAP_PT = 12.0
HEADER_SCAN_ROWS = 15
SHEET_TEXT_CAP = 400000
TABLE_PAGE_CAP = 200  # skip table extraction on docs longer than this (drawings)
TABLE_DOC_CATEGORIES_SKIP = ("Plan & Profile",)
TABLE_MAX_BYTES_PER_PAGE = 150_000  # drawing-heavy PDFs: find_tables is far too slow

# chainage / validators
CH_TOL_M = 1.0
LEN_TOL_KM = 0.001
RANGE_MIN_ROWS = 3
KML_STEP_TOL_REL = 0.10
ARITH_ABS_TOL = 1.0
ARITH_REL_TOL = 1e-6
OUTLIER_Z = 6.0
OUTLIER_MIN_VALUES = 5
DUP_CH_TOL_M = 5.0
CONTEXT_WINDOW = 80
MIN_NUMBERS_PER_PAGE = 5
QUOTE_MIN_LEN = 6
REL_TOL_AGREE = 0.001
EVAL_CH_TOL_M = 50.0
NORMATIVE_MIN_HITS = 5
TARGET_RUNTIME_NOLLM_S = 600

# LLM
GEMINI_MODEL = "gemini-2.5-flash"
GEMINI2_MODEL = "gemini-3.5-flash-lite"   # newer accounts cannot use 2.5-flash
GEMINI_RPM, GEMINI_RPD, GEMINI_TPM = 10, 250, 250_000
GROQ_MODEL = "openai/gpt-oss-120b"
GROQ_RPM, GROQ_TPM, GROQ_RPD = 30, 8_000, 1000
GROQ_MAX_OUT = 2500        # input + max_out must stay under the 8k TPM cap
GROQ_PAGE_CHAR_CAP = 3500
PAGES_PER_BATCH_GEMINI = 12
PAGES_PER_BATCH_GROQ = 2
PAGE_CHAR_CAP = 6000
LLM_MAX_OUT = 16384
LLM_TEMPERATURE = 0
LLM_TIMEOUT_S = 90
BACKOFF_BASE_S = 8.0
BACKOFF_MAX_S = 60.0
MAX_RETRIES = 6


@dataclass(frozen=True)
class Settings:
    gemini_key: str | None
    groq_key: str | None
    gemini_key2: str | None = None   # optional second key; used when the first is exhausted

    @property
    def llm_enabled(self) -> bool:
        return bool(self.gemini_key or self.gemini_key2 or self.groq_key)


def load_settings() -> Settings:
    """Read API keys from the environment.

    Returns:
        Settings with None keys when unset.
    """
    return Settings(os.getenv("GEMINI_API_KEY") or None, os.getenv("GROQ_API_KEY") or None,
                    os.getenv("GEMINI_API_KEY_2") or None)

# validators (extra)
EXTENT_NEAR_M = 500.0          # an extent endpoint this close to the majority one is "the same project"
EXTENT_LEN_REL = 0.05          # alternate-system extent must have a similar length
CONTIGUOUS_FRAC = 0.7          # share of touching row pairs for a table to count as a partition
PARTITION_MIN_ROWS = 10
LEN_NEAR_REL = 0.05            # project-length facts within 5% of the extent length are comparable
MAX_EVIDENCE = 8
OUTLIER_MIN_ABS = 1e-9
