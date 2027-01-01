"""The only file that talks to Gemini. The key comes from .env or env vars and is sent in a header, never in a URL, log or error."""
import json
import os
import random
import re
import time
import urllib.error
import urllib.request

from news import load_env

DEFAULT_MODEL = "gemini-3.1-flash-lite"
MODEL = DEFAULT_MODEL
MAX_CALLS = 800  # per run, configurable via GEMINI_MAX_CALLS
REQUEST_TIMEOUT = 60
MAX_RESPONSE_BYTES = 2 * 1024 * 1024  # 2 MB cap on API JSON responses
# Note: `calls` counts total HTTP attempts (including transient retries tracked in `errors`).
used = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "errors": 0, "by_role": {}, "by_model": {}}
_current_role = "general"
_last_call_ts = 0.0


def get_model():
    load_env()
    return os.environ.get("GEMINI_MODEL", MODEL).strip() or DEFAULT_MODEL


def get_review_model():
    load_env()
    return os.environ.get("GEMINI_REVIEW_MODEL", "").strip() or get_model()


def get_thinking_level():
    load_env()
    return os.environ.get("GEMINI_THINKING_LEVEL", "low").strip().lower()


def get_temperature():
    load_env()
    raw = os.environ.get("GEMINI_TEMPERATURE", "").strip()
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def get_max_calls():
    load_env()
    raw = os.environ.get("GEMINI_MAX_CALLS", "").strip()
    if raw.isdigit():
        return int(raw)
    return MAX_CALLS


def get_min_interval():
    load_env()
    try:
        return max(0.0, float(os.environ.get("GEMINI_MIN_INTERVAL", "0").strip() or "0"))
    except ValueError:
        return 0.0


def set_role(role):
    global _current_role
    _current_role = role


def _redact(text, key):
    return text.replace(key, "***") if key else text


def _post(body, model=None):
    load_env()
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise SystemExit("Add GEMINI_API_KEY to your environment or .env file first.")
    chosen_model = model or get_model()
    request = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{chosen_model}:generateContent",
        data=json.dumps(body).encode(), headers={"x-goog-api-key": key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise ValueError(f"Gemini response exceeded {MAX_RESPONSE_BYTES} bytes")
            return json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as error:
        message = _redact(error.read().decode("utf-8", "replace")[:600], key)
        if error.code == 400 and "thinking" in message.lower() and "thinkingConfig" in body.get("generationConfig", {}):
            body = json.loads(json.dumps(body))
            body["generationConfig"].pop("thinkingConfig", None)
            return _post(body, model=chosen_model)
        if error.code == 429:
            if "per day" in message.lower() or "perday" in message.lower():
                raise SystemExit(f"Gemini daily quota exhausted for {chosen_model}: {message[:260]}") from None
            raise ConnectionError(f"429 {message}") from None
        if error.code >= 500:
            raise ConnectionError(f"{error.code} {message[:300]}") from None
        raise SystemExit(f"Gemini error {error.code}: {message[:300]}") from None


def _retry_after_seconds(error_text, default_wait):
    m = re.search(r"retry in\s+([0-9]+(?:\.[0-9]+)?)s", error_text, re.I)
    if m:
        return min(90.0, float(m.group(1)) + 1.0)
    return default_wait


def ask(prompt, schema, thinking=None, temperature=None, model=None):
    """Gemini's answer as data matching the JSON schema."""
    level = get_thinking_level() if thinking is None else thinking
    temp = get_temperature() if temperature is None else temperature
    chosen_model = model or get_model()
    gen_cfg = {"responseMimeType": "application/json", "responseJsonSchema": schema}
    if level and level not in ("none", "off"):
        gen_cfg["thinkingConfig"] = {"thinkingLevel": level}
    if temp is not None:
        gen_cfg["temperature"] = temp
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": gen_cfg}
    limit = get_max_calls()
    role = _current_role
    min_interval = get_min_interval()
    global _last_call_ts
    for wait in (2, 8, 25, None):
        if used["calls"] >= limit:
            raise SystemExit(f"Stopped: this run reached its limit of {limit} Gemini calls.")
        if min_interval > 0:
            gap = min_interval - (time.monotonic() - _last_call_ts)
            if gap > 0:
                time.sleep(gap)
        _last_call_ts = time.monotonic()
        used["calls"] += 1
        role_stats = used["by_role"].setdefault(role, {"calls": 0, "input_tokens": 0, "output_tokens": 0})
        role_stats["calls"] += 1
        used["by_model"][chosen_model] = used["by_model"].get(chosen_model, 0) + 1
        try:
            reply = _post(body) if model is None else _post(body, model=chosen_model)
            usage = reply.get("usageMetadata", {})
            in_tok = usage.get("promptTokenCount", 0)
            out_tok = usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)
            used["input_tokens"] += in_tok
            used["output_tokens"] += out_tok
            role_stats["input_tokens"] += in_tok
            role_stats["output_tokens"] += out_tok
            text = "".join(p.get("text", "") for p in reply["candidates"][0]["content"]["parts"])
            return json.loads(text)
        except (OSError, KeyError, IndexError, ValueError) as error:
            used["errors"] += 1
            if wait is None:
                raise SystemExit(f"Gemini failed 4 times. Last problem: {type(error).__name__}: {error}")
            delay = _retry_after_seconds(str(error), wait)
            time.sleep(delay + random.uniform(0, 0.5))
