"""
Two retry approaches demonstrated side-by-side.

APPROACH 1 — Manual retry (retry_with_backoff)
  Pure Python, zero extra dependencies. Every decision is an explicit line.
  Trade-off: more boilerplate, must be invoked at every call site.

APPROACH 2 — Tenacity decorator (make_tenacity_retry)
  Declarative: policy expressed as decorator arguments.
  Trade-off: requires `tenacity` but vastly more concise.

Both implement identical semantics:
  - max_attempts = 3
  - exponential back-off: base * 2^attempt + uniform(0, 1), cap 10 s
  - only retryable exception types trigger a retry; all others re-raise immediately
  - WARNING log before each retry sleep
"""

import logging
import random
import time
from typing import Callable, Tuple, Type

import httpx
import openai
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

_log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Retryable exception sets (shared by both approaches)
# ---------------------------------------------------------------------------

OPENAI_RETRYABLE: Tuple[Type[BaseException], ...] = (
    openai.RateLimitError,       # 429 — quota / throttle
    openai.APIConnectionError,   # network failure
    openai.APITimeoutError,      # request timed out
    openai.InternalServerError,  # 500 on provider side
)
# Non-retryable OpenAI errors (AuthenticationError, BadRequestError, etc.)
# are intentionally excluded — they are config/programming errors, not transient.

OLLAMA_RETRYABLE: Tuple[Type[BaseException], ...] = (
    httpx.ConnectError,          # Ollama server not reachable
    httpx.TimeoutException,      # request timed out
    httpx.RemoteProtocolError,   # server closed connection unexpectedly
)


# ===========================================================================
# APPROACH 1 — Manual retry helper
# ===========================================================================

def retry_with_backoff(
    fn: Callable,
    *args,
    max_attempts: int = 3,
    base_delay: float = 1.0,
    retryable_exceptions: Tuple[Type[BaseException], ...] = OPENAI_RETRYABLE,
    **kwargs,
):
    """
    Invoke fn(*args, **kwargs), retrying on transient errors.

    Back-off schedule (full jitter):
        sleep = base_delay * 2**attempt + random.uniform(0, 1)

    Parameters
    ----------
    fn : callable to invoke
    *args : positional arguments forwarded to fn
    max_attempts : total tries before re-raising (default 3)
    base_delay : seed for exponential schedule in seconds (default 1.0)
    retryable_exceptions : exception types that warrant a retry
    **kwargs : keyword arguments forwarded to fn

    Contrast with Approach 2
    ------------------------
    Manual version               Tenacity equivalent
    ──────────────────────────── ───────────────────────────────────────────
    for attempt in range(n)      stop=stop_after_attempt(n)
    base * 2**attempt + jitter   wait=wait_exponential(multiplier=1, max=10)
    except retryable_exc         retry=retry_if_exception_type(...)
    log.warning(...)             before_sleep=before_sleep_log(log, WARNING)
    raise last_exc               reraise=True

    The tenacity version compresses ~30 lines into a decorator call.
    The manual version has zero extra dependencies and is fully transparent.
    """
    last_exc: BaseException | None = None

    for attempt in range(max_attempts):
        try:
            return fn(*args, **kwargs)

        except retryable_exceptions as exc:
            last_exc = exc
            delay = base_delay * (2 ** attempt) + random.uniform(0, 1)
            _log.warning(
                "[retry_with_backoff] attempt %d/%d failed: %s(%s). Retrying in %.2f s.",
                attempt + 1, max_attempts, type(exc).__name__, exc, delay,
            )
            if attempt < max_attempts - 1:
                time.sleep(delay)

        except Exception:
            raise  # non-retryable — fail fast

    raise last_exc  # type: ignore[misc]


# ===========================================================================
# APPROACH 2 — Tenacity decorator
# ===========================================================================

def make_tenacity_retry(
    retryable_exceptions: Tuple[Type[BaseException], ...],
    max_attempts: int = 3,
):
    """
    Build a tenacity @retry decorator with the same semantics as retry_with_backoff.

    Example:
        @make_tenacity_retry(OLLAMA_RETRYABLE, max_attempts=4)
        def llm_analysis(state): ...
    """
    return retry(
        stop=stop_after_attempt(max_attempts),              # mirrors range(max_attempts)
        wait=wait_exponential(multiplier=1, min=1, max=10), # mirrors base * 2^attempt
        retry=retry_if_exception_type(retryable_exceptions),# mirrors except clause
        before_sleep=before_sleep_log(_log, logging.WARNING),# mirrors log.warning
        reraise=True,                                        # mirrors raise last_exc
    )


# Pre-built decorators — import and apply directly:
#   from agent.utils.retry import openai_tenacity_retry, ollama_tenacity_retry
openai_tenacity_retry = make_tenacity_retry(OPENAI_RETRYABLE)
ollama_tenacity_retry = make_tenacity_retry(OLLAMA_RETRYABLE)
