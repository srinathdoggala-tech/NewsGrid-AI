"""Pure-stdlib causal empirical word-familiarity (Zipf-scaled document frequency) from Indian news training days.

Unlike US-centric external `wordfreq` packages, this table counts single-token document frequencies strictly across
training-window Indian journalism (`The Indian Express` & `The Hindu`, zero article text redistributed, 0 pip deps).
Falls back to morphological/bigram commonness for out-of-vocabulary tokens.

Build table:
    python wordfreq_in.py
"""
import json
import math
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NEWS_CACHE = ROOT / "data" / "news_cache"
TABLE_PATH = ROOT / "data" / "news_zipf.json"
DEFAULT_TRAIN_DAYS = ("2026-12-22", "2026-12-23", "2026-12-24", "2026-12-25", "2026-12-26")

_CACHE = None


def _tokens(text):
    return set(re.findall(r"[a-z]{3,}", str(text or "").lower()))


def build_table(train_days=DEFAULT_TRAIN_DAYS, min_df=2, out_path=TABLE_PATH):
    """Build causal document-frequency table strictly from completed training days (no future dates)."""
    df = Counter()
    n_docs = 0
    used_days = []
    for day in sorted(train_days):
        p = NEWS_CACHE / f"{day}.json"
        if not p.exists():
            continue
        articles = json.loads(p.read_text(encoding="utf-8"))
        used_days.append(day)
        for art in articles:
            n_docs += 1
            toks = _tokens(art.get("title", "") + " " + art.get("text", ""))
            for t in toks:
                df[t] += 1
    kept = {w: c for w, c in sorted(df.items()) if c >= min_df}
    payload = {
        "source": "The Indian Express & The Hindu RSS (training days only; integer DF counts, no article text)",
        "train_days": used_days,
        "max_date": max(used_days) if used_days else None,
        "n_docs": n_docs,
        "vocab_size": len(kept),
        "df": kept,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    global _CACHE
    _CACHE = payload
    return payload


def load_table(path=TABLE_PATH):
    global _CACHE
    if _CACHE is not None and path == TABLE_PATH:
        return _CACHE
    if not path.exists():
        return {"n_docs": 0, "df": {}, "train_days": [], "max_date": None}
    data = json.loads(path.read_text(encoding="utf-8"))
    if path == TABLE_PATH:
        _CACHE = data
    return data


def zipf_in(word, table=None):
    """Return Indian-news calibrated familiarity in [0.0, 1.0], using causal log-DF + smooth OOV fallback."""
    w = re.sub(r"[^a-z]", "", str(word or "").lower())
    if not w:
        return 0.0
    tbl = table if table is not None else load_table()
    n_docs = max(1, int(tbl.get("n_docs", 0)))
    count = int(tbl.get("df", {}).get(w, 0))
    if count > 0:
        # Map Laplace-smoothed log document frequency relative to corpus size into [0.25, 1.0]
        raw = math.log10(1.0 + (count / n_docs) * 1000.0) / 3.0
        return round(max(0.25, min(1.0, raw)), 4)
    # Smooth pure-stdlib fallback for unseen words (mapped to [0.0, 0.35])
    vowels = sum(1 for ch in w if ch in "aeiou") / len(w)
    rare = sum(1 for ch in w if ch in "qxzjk") / len(w)
    fb = 0.22 + 0.14 * (1.0 - abs(vowels - 0.38)) - 0.30 * rare - 0.015 * max(0, len(w) - 6)
    return round(max(0.0, min(0.35, fb)), 4)


def commonness_centered(word, table=None):
    """Zero-centered version in [-1.0, 1.0] suitable as a logistic regression feature."""
    return round(2.0 * zipf_in(word, table=table) - 1.0, 4)


if __name__ == "__main__":
    tbl = build_table()
    print(f"Built {TABLE_PATH}: n_docs={tbl['n_docs']}, vocab={tbl['vocab_size']}, train_days={tbl['train_days']} ({TABLE_PATH.stat().st_size:,} bytes)")
    for probe in ("INDIA", "CRICKET", "ROHIT", "MUMBAI", "CINEMA", "MINISTER", "SUBSTRATE", "XZQJKV"):
        print(f"  {probe:12s} df={tbl['df'].get(probe.lower(), 0):3d}  zipf_in={zipf_in(probe, tbl):.4f}  centered={commonness_centered(probe, tbl):+.4f}")
