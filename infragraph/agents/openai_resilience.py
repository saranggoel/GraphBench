"""Retries and backoff for OpenAI API rate limits and transient errors."""

from __future__ import annotations

import os
import random
import re
import sys
import time
from typing import Callable, TypeVar

T = TypeVar("T")

_RETRY_AFTER_RE = re.compile(r"try again in\s+([\d.]+)\s*s", re.IGNORECASE)


def parse_retry_after_seconds_from_message(message: str) -> float | None:
    """Parse delay hint from OpenAI 429 body text, e.g. 'Please try again in 1.546s'."""
    m = _RETRY_AFTER_RE.search(message)
    if not m:
        return None
    return max(0.0, float(m.group(1)))


def _delay_after_error(exc: BaseException, attempt: int, *, is_rate_limit: bool) -> float:
    """
    Compute sleep before retry.

    For token TPM 429s, the API often suggests sub-second waits while the minute
    window is still saturated; we enforce ``OPENAI_RETRY_MIN_SEC`` (default 4s)
    unless the parsed hint is already larger.
    """
    msg = str(exc)
    parsed = parse_retry_after_seconds_from_message(msg)
    parsed_wait = (parsed + random.uniform(0.05, 0.35)) if parsed is not None else 0.0

    base = float(os.environ.get("OPENAI_RETRY_BASE_SEC", "1.5"))
    cap = float(os.environ.get("OPENAI_RETRY_MAX_SEC", "120"))
    exponential = min(cap, base * (2**attempt) + random.uniform(0, 0.6))
    streak = attempt * float(os.environ.get("OPENAI_RETRY_STREAK_SEC", "0.85"))

    if is_rate_limit:
        min_429 = float(os.environ.get("OPENAI_RETRY_MIN_SEC", "4.0"))
        tpm_extra = float(os.environ.get("OPENAI_429_TPM_BUFFER_SEC", "2.0"))
        wait = max(min_429, parsed_wait, exponential) + streak + tpm_extra * random.uniform(0.85, 1.15)
    else:
        wait = max(parsed_wait, exponential) + streak if parsed is not None else exponential + streak

    return float(min(cap, max(0.05, wait)))


def call_with_resilient_retries(fn: Callable[[], T], *, label: str = "openai") -> T:
    """
    Run ``fn`` with retries on rate limits and transient transport/server errors.

    Environment variables:

    - ``OPENAI_MAX_RETRIES`` — max attempts per API call (default: 12)
    - ``OPENAI_RETRY_MIN_SEC`` — minimum sleep after a **429** before retry (default: 4)
    - ``OPENAI_429_TPM_BUFFER_SEC`` — extra jitter buffer on 429s for TPM windows (default: 2)
    - ``OPENAI_RETRY_STREAK_SEC`` — added per failed attempt index (default: 0.85)
    """
    max_retries = max(1, int(os.environ.get("OPENAI_MAX_RETRIES", "12")))
    try:
        from openai import APIConnectionError, APITimeoutError, RateLimitError
    except ImportError:  # pragma: no cover
        return fn()

    retryable: tuple[type, ...] = (RateLimitError, APIConnectionError, APITimeoutError)
    try:
        from openai import InternalServerError

        retryable = retryable + (InternalServerError,)
    except ImportError:
        pass

    last_err: BaseException | None = None
    for attempt in range(max_retries):
        try:
            return fn()
        except retryable as e:
            last_err = e
            if attempt == max_retries - 1:
                raise
            is_rl = isinstance(e, RateLimitError)
            wait = _delay_after_error(e, attempt, is_rate_limit=is_rl)
            if os.environ.get("OPENAI_RETRY_LOG", "").lower() in ("1", "true", "yes"):
                print(f"[{label}] retry in {wait:.2f}s ({type(e).__name__}: {e})", file=sys.stderr)
            time.sleep(wait)
    assert last_err is not None
    raise last_err
