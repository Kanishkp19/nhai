"""LLM client: cache -> Gemini -> (on failure) Groq -> optional local Ollama. REST only."""
from __future__ import annotations

import os
import re
import time

import requests
from pydantic import BaseModel, ValidationError

from config.settings import (BACKOFF_BASE_S, GEMINI2_MODEL, GEMINI_MODEL, GEMINI_RPD, GEMINI_RPM, GEMINI_TPM, GROQ_MODEL,
                             GROQ_MAX_OUT, GROQ_PAGE_CHAR_CAP, GROQ_RPD, GROQ_RPM, GROQ_TPM, LLM_CACHE_DIR,
                             LLM_MAX_OUT, LLM_TEMPERATURE, PAGE_CHAR_CAP, PAGES_PER_BATCH_GEMINI, PAGES_PER_BATCH_GROQ,
                             LLM_TIMEOUT_S, MAX_RETRIES, Settings)
from dpr.llm.cache import DiskCache, make_key
from dpr.llm.json_guard import parse_json, validate, validation_message
from dpr.llm.prompts import PROMPT_VERSION
from dpr.llm.ratelimit import RateLimiter, backoff
from dpr.log import get_logger

log = get_logger(__name__)
CHARS_PER_TOKEN = 3  # numeric tables tokenise densely
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
OLLAMA_URL = os.getenv("OLLAMA_HOST", "http://localhost:11434").rstrip("/") + "/api/chat"
OLLAMA_TIMEOUT_S = 300          # a local model on CPU/GPU is slow
OLLAMA_RPM, OLLAMA_TPM, OLLAMA_RPD = 600, 10_000_000, 1_000_000     # local: no real quota
RETRY_STATUS = {429, 500, 502, 503, 504}


class LLMError(Exception):
    """No provider could answer."""


class TransientError(LLMError):
    """Retryable provider failure (429/5xx/timeout)."""


class QuotaError(LLMError):
    """The provider's daily quota is used up: retrying cannot help, move to the next provider."""


def _call_gemini(prompt: str, model: str, api_key: str, max_tokens: int) -> str:
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": LLM_TEMPERATURE,
                                 "maxOutputTokens": max_tokens,
                                 "thinkingConfig": ({"thinkingBudget": 0} if model.startswith("gemini-2.5")
                                                    else {"thinkingLevel": "minimal"})}}
    return _post(GEMINI_URL.format(model=model), {"x-goog-api-key": api_key}, body, _pick_gemini)


def _pick_gemini(j: dict) -> str:
    """Extract text; an empty or blocked candidate is transient so retry / fallback takes over."""
    cands = j.get("candidates") or []
    parts = (cands[0].get("content") or {}).get("parts") if cands else None
    text = "".join(p.get("text", "") for p in parts or [])
    if not text.strip():
        reason = cands[0].get("finishReason") if cands else j.get("promptFeedback")
        log.warning("gemini returned no text (finishReason/promptFeedback=%s)", reason)
        raise TransientError(f"empty gemini response: {reason}")
    return text


def _call_groq(prompt: str, model: str, api_key: str, max_tokens: int) -> str:
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": LLM_TEMPERATURE,
            "max_tokens": max_tokens, "response_format": {"type": "json_object"}, "reasoning_effort": "low"}
    return _post(GROQ_URL, {"Authorization": f"Bearer {api_key}"}, body, lambda j: j["choices"][0]["message"]["content"])


def _ollama_model() -> str | None:
    """Opt-in local fallback: set OLLAMA_MODEL (e.g. gemma4:e4b) with an Ollama server running."""
    return os.getenv("OLLAMA_MODEL") or None


def _call_ollama(prompt: str, model: str, api_key: str, max_tokens: int) -> str:  # noqa: ARG001
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False, "format": "json",
            "options": {"temperature": LLM_TEMPERATURE, "num_predict": max_tokens}}
    try:
        r = requests.post(OLLAMA_URL, json=body, timeout=OLLAMA_TIMEOUT_S)
    except requests.RequestException as e:
        raise LLMError(f"ollama unreachable: {e}") from e
    if r.status_code >= 400:
        raise LLMError(f"ollama HTTP {r.status_code}: {r.text[:200]}")
    try:
        return r.json()["message"]["content"]
    except (KeyError, ValueError) as e:
        raise LLMError(f"ollama unexpected response: {e}") from e


def _post(url: str, headers: dict, body: dict, pick) -> str:  # noqa: ANN001
    try:
        r = requests.post(url, headers=headers, json=body, timeout=LLM_TIMEOUT_S)
    except requests.RequestException as e:
        raise TransientError(str(e)) from e
    if r.status_code == 429 and re.search(r"quota|RESOURCE_EXHAUSTED|per day", r.text, re.IGNORECASE) \
            and not re.search(r"per minute|retry in", r.text, re.IGNORECASE):
        raise QuotaError(f"HTTP 429 daily quota: {r.text[:120]}")
    if r.status_code in RETRY_STATUS:
        raise TransientError(f"HTTP {r.status_code}")
    if r.status_code >= 400:
        raise LLMError(f"HTTP {r.status_code}: {r.text[:200]}")
    try:
        return pick(r.json())
    except TransientError:
        raise
    except (KeyError, IndexError, ValueError) as e:
        raise LLMError(f"unexpected response shape: {e}") from e


class LLMClient:
    """Cached, rate-limited, JSON-validated completions with provider fallback."""

    def __init__(self, settings: Settings, cache: DiskCache, limiters: dict[str, RateLimiter],
                 transports: dict[str, object] | None = None, sleep=time.sleep) -> None:  # noqa: ANN001
        self.s, self.cache, self.limiters, self.sleep = settings, cache, limiters, sleep
        self.transports = transports or {"gemini": _call_gemini, "gemini2": _call_gemini, "groq": _call_groq, "ollama": _call_ollama}
        self.calls = self.cache_hits = 0

    def available(self) -> bool:
        """True if at least one provider key is configured."""
        return self.s.llm_enabled or _ollama_model() is not None

    @property
    def pages_per_batch(self) -> int:
        """Pages per prompt: large for Gemini, small when only Groq's 8k TPM cap applies."""
        return PAGES_PER_BATCH_GEMINI if (self.s.gemini_key or self.s.gemini_key2) else PAGES_PER_BATCH_GROQ

    @property
    def page_char_cap(self) -> int:
        """Per-page character cap matching the active provider's budget."""
        return PAGE_CHAR_CAP if (self.s.gemini_key or self.s.gemini_key2) else GROQ_PAGE_CHAR_CAP

    def _providers(self) -> list[tuple[str, str, str]]:
        out = []
        if self.s.gemini_key:
            out.append(("gemini", GEMINI_MODEL, self.s.gemini_key))
        if self.s.gemini_key2:
            out.append(("gemini2", GEMINI2_MODEL, self.s.gemini_key2))
        if self.s.groq_key:
            out.append(("groq", GROQ_MODEL, self.s.groq_key))
        if _ollama_model():
            out.append(("ollama", _ollama_model(), "local"))
        return out

    def _ask(self, prompt: str, max_tokens: int) -> tuple[str, str]:
        last: Exception = LLMError("no provider configured")
        for name, model, key in self._providers():
            lim = self.limiters[name]
            if lim.exhausted():
                continue
            out_cap = min(max_tokens, GROQ_MAX_OUT) if name == "groq" else max_tokens
            est = len(prompt) // CHARS_PER_TOKEN + (out_cap if name == "groq" else 0)
            if est > lim.tpm:  # can never fit this provider's per-minute window: skip, don't wait forever
                last = LLMError(f"{name}: request ~{est} tokens exceeds {lim.tpm} TPM cap")
                continue
            for attempt in range(MAX_RETRIES):
                lim.acquire(est)
                try:
                    self.calls += 1
                    return self.transports[name](prompt, model, key, out_cap), model
                except QuotaError as e:
                    last = e
                    lim.quota_hit = True
                    log.warning("%s daily quota exhausted, switching provider", name)
                    break
                except TransientError as e:
                    last = e
                    log.warning("%s transient error (%s), attempt %d", name, e, attempt + 1)
                    self.sleep(backoff(attempt))
                except LLMError as e:
                    last = e
                    break
        raise LLMError(f"all providers failed: {last}")

    def complete_json(self, task: str, prompt: str, schema: type[BaseModel], *,
                      max_tokens: int = LLM_MAX_OUT) -> BaseModel:
        """Return a validated ``schema`` instance (cache first, one repair retry).

        Raises:
            LLMError: no provider answered or the output stayed invalid.
        """
        model_tag = ",".join(dict.fromkeys(m for n, m, _ in self._providers() if n != "gemini2"))  # unique: a 2nd key must not bust the cache
        key = make_key(task, prompt, model_tag, schema.__name__, PROMPT_VERSION)
        cached = self.cache.get(key)
        if cached:
            self.cache_hits += 1
            return validate(parse_json(cached), schema)
        text, _ = self._ask(prompt, max_tokens)
        try:
            obj = validate(parse_json(text), schema)
        except (ValueError, ValidationError) as e:
            text, _ = self._ask(prompt + f"\n\nYour previous output was invalid ({validation_message(e)}). "
                                         "Return valid JSON only.", max_tokens)
            try:
                obj = validate(parse_json(text), schema)
            except (ValueError, ValidationError) as e2:
                raise LLMError(f"invalid JSON after repair: {validation_message(e2)}") from e2
        self.cache.put(key, text)
        return obj


def build_client(settings: Settings) -> LLMClient:
    """Client with real limiters and the on-disk cache."""
    usage = LLM_CACHE_DIR / "_usage.json"
    lims = {"gemini": RateLimiter(GEMINI_RPM, GEMINI_TPM, GEMINI_RPD, usage, "gemini"),
            "gemini2": RateLimiter(GEMINI_RPM, GEMINI_TPM, GEMINI_RPD, usage, "gemini2"),
            "groq": RateLimiter(GROQ_RPM, GROQ_TPM, GROQ_RPD, usage, "groq"),
            "ollama": RateLimiter(OLLAMA_RPM, OLLAMA_TPM, OLLAMA_RPD, usage, "ollama")}
    return LLMClient(settings, DiskCache(LLM_CACHE_DIR), lims)


_ = BACKOFF_BASE_S
