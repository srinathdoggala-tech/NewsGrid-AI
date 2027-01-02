# Bayesian Surrogate + Clue-Tier Evaluation

Model: `gemini-3.5-flash-lite` · Player SHA-256: `fed14288786c9bad...` · Days: `n=3` unseen · LLM cache files: `486` · Replay: `True`

| Arm | Mean off-target | On-target rate | Mean solved | Held-out Brier | Base-rate Brier | BSS |
|---|---:|---:|---:|---:|---:|---:|
| Baseline (`w=0`, tier 1) | **2.33** | 44% (4/9) | 6.22 | 0.1231 (OOD `w_map`) | 0.1728 | +28.8% |
| Surrogate full (`w_map`, tiers 1–3 + 2-pass MC) | **0.67** | 78% (7/9) | 5.67 | **0.1080** | 0.2066 | **+47.7%** |

Paired delta (`sbase → sfinal`): **`-1.667`** off-target · 95% CI `[-4.00, +0.00]` · exact sign-flip `p = 0.5000` (`n = 3` days).
Coin-flip reference (`w=0`): `0.2500` · Cross-day repeats: `0` · Train/final overlap: `0`.
Exported submission puzzles: `deliverables/final-1.json` (2026-12-30), `deliverables/final-2.json` (2026-12-31), `deliverables/final-3.json` (2027-01-01).
