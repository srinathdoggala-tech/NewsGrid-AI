# Bayesian Surrogate + Clue-Tier Evaluation

Model: `gemini-3.5-flash-lite` · Player SHA-256: `fed14288786c9bad...` · Days: `n=6` unseen · LLM cache files: `578` · Replay: `True`

| Arm | Mean off-target | On-target rate | Mean solved | Held-out Brier | Base-rate Brier | BSS |
|---|---:|---:|---:|---:|---:|---:|
| Baseline (`w=0`, tier 1) | **2.50** | 44% (8/18) | 5.67 | 0.1461 (OOD `w_map`) | 0.2023 | +27.8% |
| Surrogate words only (`w_map`, tier 1) | **1.83** | 50% (9/18) | 6.11 | 0.1623 (OOD `w_map`) | 0.1775 | +8.6% |
| Surrogate full (`w_map`, tiers 1–3 + 2-pass MC) | **2.17** | 39% (7/18) | 5.44 | **0.1947** | 0.2174 | **+10.5%** |

Paired delta (`sbase → sfinal`): **`-0.333`** off-target · 95% CI `[-2.00, +1.00]` · exact sign-flip `p = 0.8750` (`n = 6` days).
Coin-flip reference (`w=0`): `0.2500` · Cross-day repeats: `0` · Train/final overlap: `0`.
Exported submission puzzles: `deliverables/final-1.json` (2026-12-30), `deliverables/final-2.json` (2026-12-31), `deliverables/final-3.json` (2027-01-01).
