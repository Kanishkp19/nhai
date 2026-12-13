"""Number + unit parsing and safe span arithmetic (no eval)."""
from __future__ import annotations

import ast
import operator
import re

UNIT_ALIASES: dict[str, str] = {
    "m": "m", "mtr": "m", "mtrs": "m", "metre": "m", "metres": "m", "meter": "m", "meters": "m",
    "km": "km", "kms": "km", "kilometre": "km", "kilometres": "km",
    "kmph": "km/h", "km/h": "km/h", "km/hr": "km/h", "kph": "km/h",
    "%": "%", "percent": "%", "nos": "nos", "no": "nos", "no.": "nos", "nos.": "nos",
    "rs": "INR", "rs.": "INR", "inr": "INR", "cr": "cr", "crore": "cr", "crores": "cr",
    "lakh": "lakh", "lakhs": "lakh", "mm": "mm", "cm": "cm", "sqm": "sqm", "cum": "cum",
}
_NUM = r"[-+]?\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|[-+]?\d+(?:\.\d+)?"
_QTY = re.compile(rf"(?P<n>{_NUM})\s*(?P<u>km/h|km/hr|kmph|kph|kms?|mtrs?|metres?|meters?|m|%|mm|cm|nos\.?|rs\.?|cr(?:ores?)?|lakhs?)?(?![A-Za-z])",
                  re.IGNORECASE)
_SPAN = re.compile(r"^\s*\d+(?:\.\d+)?\s*[xX×*]\s*\d+(?:\.\d+)?(?:\s*\+\s*\d+(?:\.\d+)?\s*[xX×*]\s*\d+(?:\.\d+)?)*\s*$")
_OPS = {ast.Add: operator.add, ast.Mult: operator.mul}


def parse_number(s: str) -> float | None:
    """Parse "1,23,456" / "5.50" to float."""
    try:
        return float(s.replace(",", ""))
    except ValueError:
        return None


def parse_quantity(text: str) -> tuple[float, str | None] | None:
    """Parse the first number+unit in text.

    Returns:
        (value, normalised unit or None) or None.
    """
    m = _QTY.search(text)
    if not m:
        return None
    v = parse_number(m["n"])
    if v is None:
        return None
    u = m["u"].lower() if m["u"] else None
    return v, UNIT_ALIASES.get(u, u) if u else None


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval_node(node.left), _eval_node(node.right))
    raise ValueError("unsupported span expression")


def eval_span_expr(text: str) -> float | None:
    """Total of "4x30 + 4x35 + 4x30" -> 380. Safe: AST of +,* on numbers only.

    Returns:
        Total, or None when ``text`` is not a span expression.
    """
    if not _SPAN.match(text):
        return None
    expr = re.sub(r"[xX×]", "*", text.strip())
    try:
        return _eval_node(ast.parse(expr, mode="eval").body)
    except (ValueError, SyntaxError):
        return None


_TO_BASE = {"km": ("m", 1000.0), "cm": ("m", 0.01), "mm": ("m", 0.001), "cr": ("INR", 1e7),
            "lakh": ("INR", 1e5)}


def to_base(value: float, unit: str | None) -> tuple[float, str | None]:
    """Convert to base unit (m, km/h, %, INR)."""
    if unit in _TO_BASE:
        base, f = _TO_BASE[unit]
        return value * f, base
    return value, unit
