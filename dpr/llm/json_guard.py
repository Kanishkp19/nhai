"""Extract and validate JSON from model output."""
from __future__ import annotations

import json
import re

from pydantic import BaseModel, ValidationError

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def parse_json(text: str) -> dict | list:
    """Strip code fences and parse the outermost JSON value.

    Raises:
        ValueError: if no JSON can be found.
    """
    t = _FENCE.sub("", text.strip())
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    for o, c in (("{", "}"), ("[", "]")):
        i, j = t.find(o), t.rfind(c)
        if 0 <= i < j:
            try:
                return json.loads(t[i:j + 1])
            except json.JSONDecodeError:
                continue
    raise ValueError("no JSON found in model output")


def validate(obj: dict | list, schema: type[BaseModel]) -> BaseModel:
    """Validate against a pydantic model (lists are wrapped under the model's only field).

    Raises:
        ValidationError: on schema mismatch.
    """
    if isinstance(obj, list) and len(schema.model_fields) == 1:
        obj = {next(iter(schema.model_fields)): obj}
    return schema.model_validate(obj)


def validation_message(e: ValidationError | ValueError) -> str:
    """Short error text for the repair prompt."""
    return str(e)[:500]
