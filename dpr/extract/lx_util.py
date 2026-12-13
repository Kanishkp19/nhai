"""Shared LangExtract call with an on-disk cache (LangExtract bypasses our LLM client, so it needs its own)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from config.settings import GEMINI2_MODEL, GEMINI_MODEL, Settings
from dpr.log import get_logger

log = get_logger(__name__)
CACHE_DIR = Path(".cache") / "langextract"
MAX_CHARS = 6000


def available() -> bool:
    """True when the optional langextract package is installed."""
    try:
        import langextract  # noqa: F401
    except ImportError:
        log.info("langextract not installed: prose-based extraction skipped (pip install -r requirements-optional.txt)")
        return False
    return True


def credentials(settings: Settings) -> tuple[str, str] | None:
    """(key, model): the second key first, so the first key's daily quota stays for the main stages."""
    if settings.gemini_key2:
        return settings.gemini_key2, GEMINI2_MODEL
    if settings.gemini_key:
        return settings.gemini_key, GEMINI_MODEL
    return None


def run(name: str, text: str, prompt: str, examples, settings: Settings) -> list[tuple[str, dict]]:  # noqa: ANN001
    """Extractions (text, attributes) for one page; cached by content, [] on any failure."""
    cred = credentials(settings)
    if cred is None:
        return []
    text = text[:MAX_CHARS]
    path = CACHE_DIR / f"{name}-{hashlib.sha1((prompt + text).encode()).hexdigest()}.json"
    if path.exists():
        return [tuple(x) for x in json.loads(path.read_text())]
    import langextract as lx
    try:
        res = lx.extract(text_or_documents=text, prompt_description=prompt, examples=examples, model_id=cred[1],
                         api_key=cred[0], show_progress=False)
    except Exception as e:  # noqa: BLE001 - optional enrichment
        log.warning("langextract %s failed: %s", name, str(e)[:150])
        return []
    out = [(x.extraction_text or "", dict(x.attributes or {})) for x in res.extractions or []]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out))
    return out
