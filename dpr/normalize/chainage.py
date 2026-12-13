"""Chainage parsing and formatting. Generic: no road-rule knowledge."""
from __future__ import annotations

import re
from typing import Literal

from config.settings import CONTEXT_WINDOW
from dpr.models import Chainage

CH_PATTERN = re.compile(
    r"(?<![\d/.+])(?P<pre>km\.?|ch\.?|chainage)?\s*(?P<km>\d{1,4})\s*[+/]\s*(?P<m>\d{3}(?:\.\d+)?)(?![\d/+])",
    re.IGNORECASE)
_RANGE_SEP = r"\s*(?:to|-|–|—|upto|up to|and)\s*(?:km\.?\s*|ch\.?\s*)?"
_RANGE = re.compile(r"(?:from\s+)?(?:km\.?\s*|ch\.?\s*)?" + r"(?P<a>\d{1,4}\s*[+/]\s*\d{3}(?:\.\d+)?)"
                    + _RANGE_SEP + r"(?P<b>\d{1,4}\s*[+/]\s*\d{3}(?:\.\d+)?)", re.IGNORECASE)
_KM_DEC = re.compile(r"\bkm\.?\s*(\d{1,4}\.\d{1,3})\b", re.IGNORECASE)
_BRANCH_CELL = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([A-Za-z]{1,2})?\s*$")
_EXISTING = re.compile(r"\bexist(?:ing)?\b", re.IGNORECASE)
_DESIGN = re.compile(r"\b(?:design|proposed|new)\b", re.IGNORECASE)


def _to_m(km: str, m: str) -> float:
    return int(km) * 1000 + float(m)


def infer_system(context: str) -> Literal["design", "existing", "unknown"]:
    """Guess chainage system from the qualifier word nearest the end of ``context``.

    Args:
        context: text preceding (and around) a chainage.

    Returns:
        "design", "existing" or "unknown".
    """
    ctx = context[-CONTEXT_WINDOW:]
    ex = [m.end() for m in _EXISTING.finditer(ctx)]
    de = [m.end() for m in _DESIGN.finditer(ctx)]
    if not ex and not de:
        return "unknown"
    if ex and (not de or ex[-1] > de[-1]):
        return "existing"
    return "design"


def parse_chainage(text: str, context: str = "") -> Chainage | None:
    """Parse the first chainage in ``text``.

    Args:
        text: e.g. "116+670", "km 118/745", "119+247.15 KM".
        context: surrounding text used to infer the system.

    Returns:
        Chainage or None if no chainage is present.
    """
    m = CH_PATTERN.search(text)
    if not m:
        return None
    return Chainage(metres=_to_m(m["km"], m["m"]), raw=m.group(0).strip(),
                    system=infer_system(context or text[: m.start()]))


def find_chainages(text: str) -> list[tuple[Chainage, tuple[int, int]]]:
    """All chainages in text with their spans."""
    out = []
    for m in CH_PATTERN.finditer(text):
        ch = Chainage(metres=_to_m(m["km"], m["m"]), raw=m.group(0).strip(),
                      system=infer_system(text[max(0, m.start() - CONTEXT_WINDOW): m.start()]))
        out.append((ch, m.span()))
    return out


def parse_range(text: str) -> tuple[Chainage, Chainage] | None:
    """Parse "X to Y", "X - Y", "from km X to km Y"."""
    m = _RANGE.search(text)
    if not m:
        return None
    a, b = parse_chainage(m["a"]), parse_chainage(m["b"])
    if not a or not b:
        return None
    sysm = infer_system(text[: m.start()] + " " + text[m.start(): m.end() + CONTEXT_WINDOW])
    a.system = b.system = sysm
    return a, b


def parse_chainage_metres_cell(value: float | str, header: str) -> Chainage | None:
    """Parse an xlsx chainage cell: metres as number, or "100 A" with a branch suffix.

    Args:
        value: cell value.
        header: column header (used for the system hint).

    Returns:
        Chainage or None.
    """
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return Chainage(metres=float(value), raw=str(value), system=infer_system(header))
    s = str(value).strip()
    ch = parse_chainage(s, header)
    if ch:
        return ch
    m = _BRANCH_CELL.match(s)
    if not m:
        return None
    return Chainage(metres=float(m[1]), raw=s, system=infer_system(header), branch=m[2])


def format_chainage(metres: float) -> str:
    """116670 -> "116+670"."""
    km, rem = divmod(round(metres, 3), 1000)
    rem_s = f"{rem:06.2f}".rstrip("0").rstrip(".") if rem % 1 else f"{int(rem):03d}"
    return f"{int(km)}+{rem_s}"


def km_decimal_to_metres(text: str) -> float | None:
    """"Km 202.815" -> 202815. Only with an explicit km prefix."""
    m = _KM_DEC.search(text)
    return round(float(m[1]) * 1000, 3) if m else None
