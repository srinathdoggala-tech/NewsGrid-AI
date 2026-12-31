"""The only file that talks to Gemini. The key comes from .env or env vars and is sent in a header, never in a URL, log or error."""
import json
import os
import random
import re
import time
import urllib.error
import urllib.request

from news import load_env

DEFAULT_MODEL = "gemini-3.5-flash-lite"
MODEL = DEFAULT_MODEL
MAX_CALLS = 600  # per run, configurable via GEMINI_MAX_CALLS
REQUEST_TIMEOUT = 60
used = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "errors": 0, "by_role": {}, "by_model": {}}
_current_role = "general"
_last_call_ts = 0.0


def get_model():
    load_env()
    return os.environ.get("GEMINI_MODEL", MODEL).strip() or DEFAULT_MODEL


def get_thinking_level():
    load_env()
    return os.environ.get("GEMINI_THINKING_LEVEL", "low").strip().lower()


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


def _post(body):
    load_env()
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise SystemExit("Add GEMINI_API_KEY to your environment or .env file first.")
    model = get_model()
    request = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode(), headers={"x-goog-api-key": key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        message = _redact(error.read().decode("utf-8", "replace")[:600], key)
        if error.code == 400 and "thinking" in message.lower() and "thinkingConfig" in body.get("generationConfig", {}):
            # Model does not support thinkingConfig; retry once without it.
            body = json.loads(json.dumps(body))
            body["generationConfig"].pop("thinkingConfig", None)
            return _post(body)
        if error.code == 429:
            if "per day" in message.lower() or "perday" in message.lower():
                raise SystemExit(f"Gemini daily quota exhausted for {model}: {message[:260]}") from None
            raise ConnectionError(f"429 {message}") from None
        if error.code >= 500:
            raise ConnectionError(f"{error.code} {message[:300]}") from None
        raise SystemExit(f"Gemini error {error.code}: {message[:300]}") from None


def _retry_after_seconds(error_text, default_wait):
    m = re.search(r"retry in\s+([0-9]+(?:\.[0-9]+)?)s", error_text, re.I)
    if m:
        return min(90.0, float(m.group(1)) + 1.0)
    return default_wait


def ask(prompt, schema, thinking=None, temperature=None):
    """Gemini's answer as data matching the JSON schema."""
    level = get_thinking_level() if thinking is None else thinking
    gen_cfg = {"responseMimeType": "application/json", "responseJsonSchema": schema}
    if level and level not in ("none", "off"):
        gen_cfg["thinkingConfig"] = {"thinkingLevel": level}
    if temperature is not None:
        gen_cfg["temperature"] = temperature
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": gen_cfg}
    limit = get_max_calls()
    role = _current_role
    model = get_model()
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
        used["by_model"][model] = used["by_model"].get(model, 0) + 1
        try:
            reply = _post(body)
            usage = reply.get("usageMetadata", {})
            in_tok = usage.get("promptTokenCount", 0)
            out_tok = usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)
            used["input_tokens"] += in_tok
            used["output_tokens"] += out_tok
            role_stats["input_tokens"] += in_tok
            role_stats["output_tokens"] += out_tok
            text = "".join(p.get("text", "") for p in reply["candidates"][0]["content"]["parts"])
            return json.loads(text)
        except (OSError, KeyError, IndexError, ValueError) as error:  # busy, timed out, or malformed/cut-off reply
            used["errors"] += 1
            if wait is None:
                raise SystemExit(f"Gemini failed 4 times. Last problem: {type(error).__name__}: {error}")
            delay = _retry_after_seconds(str(error), wait)
            time.sleep(delay + random.uniform(0, 0.5))
