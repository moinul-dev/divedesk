"""Shared Gemini caller: current model, 404 auto-fallback, clear errors.

Dec 2026: gemini-2.5-flash retired (Moinul hit HTTP 404 on his real
laptop). Default is gemini-3.8-flash; if a model 404s we walk the
fallback chain and remember the working model in local config.
The API key is never included in any message.
"""
import json
import re
import time
import urllib.error
import urllib.request

DEFAULT_MODEL = "gemini-3.8-flash"
FALLBACK_MODELS = ["gemini-3.8-flash", "gemini-3.6-flash",
                   "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]


class GeminiError(RuntimeError):
    """HTTP error with the API's own message, key redacted."""

    def __init__(self, status, message, model=None):
        self.status = status
        self.model = model
        super().__init__(message)


def is_retired_model(model):
    """gemini-1.x / 2.x ids are retired; auto-upgrade them."""
    m = re.match(r"gemini-(\d+)\.", str(model or ""))
    return bool(m and int(m.group(1)) < 3)


def model_url(model):
    return ("https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent")


def parse_error_body(raw, api_key=""):
    """Extract error.message from an API error body; redact the key."""
    text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw or "")
    try:
        msg = json.loads(text)["error"]["message"]
    except Exception:
        msg = text.strip()[:300]
    if api_key and api_key in msg:
        msg = msg.replace(api_key, "***REDACTED***")
    return msg or "no detail from API"


def _default_transport(url, body, headers):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read())


def _remember(model):
    try:
        from . import config
        cfg = config.load()
        if cfg.get("model") != model:
            cfg["model"] = model
            config.save(cfg)
    except Exception:
        pass


RETRYABLE = {429, 500, 502, 503, 504}


def retry_delay(attempt, base=1.0, retry_after=None, cap=30.0):
    """Exponential backoff; honour Retry-After when the API sends it."""
    if retry_after:
        try:
            return min(cap, max(0.0, float(retry_after)))
        except (TypeError, ValueError):
            pass
    return min(cap, base * (2 ** attempt))


def _retry_after_of(error):
    headers = getattr(error, "headers", None) or getattr(error, "hdrs", None)
    try:
        return headers.get("Retry-After") if headers else None
    except Exception:
        return None


def call_generate_content(api_key, body, model=None, transport=None,
                          on_notice=None, remember=True,
                          max_retries=3, sleep_fn=time.sleep):
    """POST generateContent; on 404 walk FALLBACK_MODELS.

    Transient failures (429, 5xx, network/timeout) retry with
    backoff, honouring Retry-After. Returns (data, working_model).
    Raises GeminiError with a clear Bangla/English hint when every
    model/retry fails. No retry can fix a bad key - that fails fast.
    """
    if not api_key:
        raise ValueError("Gemini API key missing - add it in Settings")
    start = model or DEFAULT_MODEL
    if is_retired_model(start):
        start = DEFAULT_MODEL
    chain = [start] + [m for m in FALLBACK_MODELS if m != start]
    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
    send = transport or _default_transport
    last = None
    for i, candidate in enumerate(chain):
        for attempt in range(max_retries + 1):
            try:
                data = send(model_url(candidate), body, headers)
            except urllib.error.HTTPError as e:
                detail = parse_error_body(
                    e.read() if e.fp else b"", api_key)
                last = GeminiError(e.code, detail, candidate)
                if e.code == 404:
                    break  # next model in chain
                if e.code in RETRYABLE and attempt < max_retries:
                    delay = retry_delay(attempt,
                                        retry_after=_retry_after_of(e))
                    if on_notice:
                        on_notice(f"Problem: HTTP {e.code} ({detail}); "
                                  f"retry {attempt + 1}/{max_retries} "
                                  f"in {delay:.0f}s")
                    sleep_fn(delay)
                    continue
                break
            except (urllib.error.URLError, TimeoutError,
                    ConnectionError) as e:
                reason = getattr(e, "reason", e)
                last = GeminiError(0, f"network error: {reason}",
                                   candidate)
                if attempt < max_retries:
                    delay = retry_delay(attempt)
                    if on_notice:
                        on_notice(f"Problem: network ({reason}); "
                                  f"retry {attempt + 1}/{max_retries} "
                                  f"in {delay:.0f}s")
                    sleep_fn(delay)
                    continue
                break
            if candidate != start and on_notice:
                on_notice(f"Model {candidate} works - saved for next time.")
            if remember:
                _remember(candidate)
            return data, candidate
        if last and last.status == 404 and i + 1 < len(chain):
            if on_notice:
                on_notice(f"Problem: model {candidate} not found "
                          f"({last}), trying {chain[i + 1]}")
            continue
        break
    hint = " Hint: check your API key in Settings and your internet."
    raise GeminiError(last.status if last else 0,
                      f"Gemini HTTP {last.status if last else '?'} "
                      f"on model {last.model if last else start}: "
                      f"{last}{hint}",
                      last.model if last else start)
