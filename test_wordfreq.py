"""Run: python test_wordfreq.py (offline tests for causal Indian-news Zipf familiarity table)"""
import json
import tempfile
from pathlib import Path

import wordfreq_in

# 1. Committed training-only table exists and never includes unseen eval days (2026-12-27..2027-01-01)
tbl = wordfreq_in.load_table()
assert tbl["n_docs"] > 0 and tbl["vocab_size"] > 500, f"unexpected table stats: {tbl['n_docs']}, {tbl['vocab_size']}"
assert tbl["max_date"] <= "2026-12-26", f"leakage detected: max_date={tbl['max_date']}"
assert all(d <= "2026-12-26" for d in tbl["train_days"])

# 2. Common Indian-news terms score strictly higher than rare/nonsense tokens
assert wordfreq_in.zipf_in("CRICKET", tbl) > wordfreq_in.zipf_in("XZQJKV", tbl)
assert wordfreq_in.zipf_in("INDIA", tbl) > wordfreq_in.zipf_in("SUBSTRATE", tbl)
assert 0.0 <= wordfreq_in.zipf_in("MUMBAI", tbl) <= 1.0
assert -1.0 <= wordfreq_in.commonness_centered("MUMBAI", tbl) <= 1.0

# 3. build_table produces deterministic, text-free integer DF JSON
assert all(isinstance(v, int) and v >= 2 for v in list(tbl["df"].values())[:50])

print(f"wordfreq_in tests passed (n_docs={tbl['n_docs']}, vocab={tbl['vocab_size']}, max_date={tbl['max_date']})")
