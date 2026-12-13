"""Logging setup."""
from __future__ import annotations

import logging

from config.settings import OUT_DIR

_FMT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
_configured = False


def get_logger(name: str) -> logging.Logger:
    """Return a logger writing to stderr and out/dpr.log.

    Args:
        name: logger name.

    Returns:
        Configured logger.
    """
    global _configured
    if not _configured:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(level=logging.INFO, format=_FMT, handlers=[
            logging.StreamHandler(), logging.FileHandler(OUT_DIR / "dpr.log")])
        _configured = True
    return logging.getLogger(name)
