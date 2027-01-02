# Improvement Log — Bayesian Surrogate + Clue-Tier Creator

Written automatically by `surrogate_run.py`. Target: each persona solves **5 or 6 of 8** words (`off_target = 0` is perfect).
Model: `gemini-3.5-flash-lite` · Player SHA-256: `9c3b419cc1c8ca72...` · Prior: `w ~ N(0, 2I)`

Each round evaluates on a brand-new day *before* fitting `w_map` on that round's observations (strictly out-of-sample pre-play Brier).

## Round 1: 2026-12-22

| Persona | Solved | Off target |
|---|---:|---:|
| sports_fan | 6 of 8 | 0 |
| entertainment_fan | 8 of 8 | 2 |
| current_affairs_fan | 6 of 8 | 0 |

- **Total off-target:** `2` · **Pre-play Brier:** `0.25` · **Cumulative observations:** `24`
- **Clue tiers selected:** `{'t1': 8}`
- **Largest `w_map` updates after round:** `hl_solvable` +0.00→+1.62, `in_any_headline` +0.00→+0.78, `length_scaled` +0.00→-0.76, `zipf_in` +0.00→+0.68

## Round 2: 2026-12-23

| Persona | Solved | Off target |
|---|---:|---:|
| sports_fan | 8 of 8 | 2 |
| entertainment_fan | 8 of 8 | 2 |
| current_affairs_fan | 8 of 8 | 2 |

- **Total off-target:** `6` · **Pre-play Brier:** `0.011` · **Cumulative observations:** `48`
- **Clue tiers selected:** `{'t1': 3, 't2': 5}`
- **Largest `w_map` updates after round:** `tier2` +0.00→+0.66, `in_any_headline` +0.78→+1.29, `in_reading_set` +0.64→+0.88, `length_scaled` -0.76→-0.64

## Round 3: 2026-12-24

| Persona | Solved | Off target |
|---|---:|---:|
| sports_fan | 4 of 8 | 1 |
| entertainment_fan | 4 of 8 | 1 |
| current_affairs_fan | 4 of 8 | 1 |

- **Total off-target:** `3` · **Pre-play Brier:** `0.1865` · **Cumulative observations:** `72`
- **Clue tiers selected:** `{'t1': 5, 't2': 1, 't3': 2}`
- **Largest `w_map` updates after round:** `tier3` +0.00→-1.63, `bias` +0.45→-0.37, `hl_solvable` +1.61→+2.19, `in_any_headline` +1.29→+1.78

## Round 4: 2026-12-25

| Persona | Solved | Off target |
|---|---:|---:|
| sports_fan | 6 of 8 | 0 |
| entertainment_fan | 7 of 8 | 1 |
| current_affairs_fan | 7 of 8 | 1 |

- **Total off-target:** `2` · **Pre-play Brier:** `0.1975` · **Cumulative observations:** `96`
- **Clue tiers selected:** `{'t1': 4, 't3': 4}`
- **Largest `w_map` updates after round:** `in_any_headline` +1.78→+0.78, `length_scaled` -0.84→-0.08, `tier3` -1.63→-2.22, `revealed_fraction` +0.32→+0.83

## Round 5: 2026-12-26

| Persona | Solved | Off target |
|---|---:|---:|
| sports_fan | 6 of 8 | 0 |
| entertainment_fan | 5 of 8 | 0 |
| current_affairs_fan | 5 of 8 | 0 |

- **Total off-target:** `0` · **Pre-play Brier:** `0.035` · **Cumulative observations:** `120`
- **Clue tiers selected:** `{'t1': 6, 't3': 2}`
- **Largest `w_map` updates after round:** `tier3` -2.22→-2.51, `zipf_in` +1.30→+1.57, `in_any_headline` +0.78→+1.04, `length_scaled` -0.08→+0.16

## Frozen Unseen Evaluation Summary

- **Unseen days (`n = 6`):** `2026-12-27` to `2027-01-01`
- **Baseline (`w=0`, tier 1) → Surrogate (`w_map`, tiers 1–3 + exact 256-state DP):** `2.50` → **`1.83`** off-target (`50%` → **`56%`** on-target)
- **Calibration on `sfinal`:** Brier `0.1548` vs constant base-rate `0.2006` (**BSS `+22.9%`**), coin-flip `w=0`: `0.2500`
- **OOD calibration on `sbase`:** Brier `0.1177` vs base-rate `0.1443`
- **Tier weight check:** `tier2 = 0.5441`, `tier3 = -2.7162`, `strict_monotonic = False`

### 3-Arm Live Ablation (Word Selection vs. Tier Selection)

| Arm | Mean off-target | On-target rate | Mean solved |
|---|---:|---:|---:|
| `sbase` (`w=0`, tier 1) | 2.50 | 50% | 6.56 |
| `sword` (`w_map`, tier 1 only) | 2.83 | 39% | 5.83 |
| `sfinal` (`w_map`, tiers 1–3) | **1.83** | **56%** | **5.78** |
