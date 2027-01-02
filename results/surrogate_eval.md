# Bayesian Surrogate + Clue-Tier Evaluation

Creator model: `gemini-3.5-flash-lite` · Player model: `gemini-3.1-flash-lite` · Scorer: `exact_256_dp` · Player SHA-256: `9c3b419cc1c8ca72...` · Days: `n=6` unseen · LLM cache files: `894` · Replay: `True`

| Arm | Mean off-target | On-target rate | Mean solved | Held-out Brier | Base-rate Brier | BSS |
|---|---:|---:|---:|---:|---:|---:|
| Baseline (`w=0`, tier 1) | **2.50** | 50% (9/18) | 6.56 | 0.1177 (OOD `w_map`) | 0.1443 | +18.4% |
| Surrogate words only (`w_map`, tier 1) | **2.83** | 39% (7/18) | 5.83 | 0.1580 (OOD `w_map`) | 0.1951 | +19.0% |
| Surrogate full (`w_map`, tiers 1–3 + exact 256-state DP) | **1.83** | 56% (10/18) | 5.78 | **0.1548** | 0.2006 | **+22.9%** |

Paired delta (`sbase → sfinal`): **`-0.667`** off-target · 95% CI `[-2.17, +0.50]` · exact sign-flip `p = 0.6875` (`n = 6` days).
Coin-flip reference (`w=0`): `0.2500` · Cross-day repeats: `0` · Train/final overlap: `0`.
Exported submission puzzles: `deliverables/final-1.json` (2026-12-30), `deliverables/final-2.json` (2026-12-31), `deliverables/final-3.json` (2027-01-01).
