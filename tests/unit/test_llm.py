import pytest
from pydantic import BaseModel

from config.settings import Settings
from dpr.llm.cache import DiskCache
from dpr.llm.client import LLMClient, LLMError, TransientError
from dpr.llm.json_guard import parse_json
from dpr.llm.ratelimit import RateLimiter


class Out(BaseModel):
    items: list[int]


def _client(tmp_path, gem, groq=None, keys=("g", "q")):
    lim = {n: RateLimiter(1000, 10**9, 10**6) for n in ("gemini", "groq")}
    return LLMClient(Settings(*keys), DiskCache(tmp_path), lim, {"gemini": gem, "groq": groq or gem}, sleep=lambda s: None)


def test_parse_fenced():
    assert parse_json('```json\n{"a":1}\n```') == {"a": 1}


def test_cache_hit_skips_call(tmp_path):
    calls = []
    c = _client(tmp_path, lambda *a: calls.append(1) or '{"items":[1]}')
    c.complete_json("t", "p", Out)
    c.complete_json("t", "p", Out)
    assert len(calls) == 1 and c.cache_hits == 1


def test_429_falls_back_to_groq(tmp_path):
    def gem(*a):
        raise TransientError("HTTP 429")
    c = _client(tmp_path, gem, lambda *a: '{"items":[2]}')
    assert c.complete_json("t", "p", Out).items == [2]


def test_bad_json_repairs_once_then_errors(tmp_path):
    c = _client(tmp_path, lambda *a: "not json", keys=("g", None))
    with pytest.raises(LLMError):
        c.complete_json("t", "p", Out)
    assert c.calls == 2
