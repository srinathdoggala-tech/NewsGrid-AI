# Improvement Log — Bayesian Surrogate + Clue-Tier Creator

Written automatically by `surrogate_run.py`. Target: each persona solves **5 or 6 of 8** words (`off_target = 0` is perfect).
Model: `gemini-3.5-flash-lite` · Player SHA-256: `fed14288786c9bad...` · Prior: `w ~ N(0, 2I)`

Each round evaluates on a brand-new day *before* fitting `w_map` on that round's observations (strictly out-of-sample pre-play Brier).

## Round 1: 2026-12-25

| Persona | Solved | Off target |
|---|---:|---:|
| sports_fan | 6 of 8 | 0 |
| entertainment_fan | 7 of 8 | 1 |
| current_affairs_fan | 6 of 8 | 0 |

- **Total off-target:** `1` · **Pre-play Brier:** `0.25` · **Cumulative observations:** `24`
- **Clue tiers selected:** `{'t1': 8}`
- **Largest `w_map` updates after round:** `in_any_headline` +0.00→+1.43, `in_reading_set` +0.00→+1.07, `length_scaled` +0.00→-0.32, `bias` +0.00→+0.18

## Round 2: 2026-12-26

| Persona | Solved | Off target |
|---|---:|---:|
| sports_fan | 4 of 8 | 1 |
| entertainment_fan | 5 of 8 | 0 |
| current_affairs_fan | 6 of 8 | 0 |

- **Total off-target:** `1` · **Pre-play Brier:** `0.1237` · **Cumulative observations:** `47`
- **Clue tiers selected:** `{'t1': 3, 't2': 1, 't3': 4}`
- **Largest `w_map` updates after round:** `tier3` +0.00→-1.19, `in_reading_set` +1.07→+1.71, `bias` +0.18→-0.31, `in_any_headline` +1.43→+1.90

## Round 3: 2026-12-27

| Persona | Solved | Off target |
|---|---:|---:|
| sports_fan | 6 of 8 | 0 |
| entertainment_fan | 6 of 8 | 0 |
| current_affairs_fan | 5 of 8 | 0 |

- **Total off-target:** `0` · **Pre-play Brier:** `0.1147` · **Cumulative observations:** `71`
- **Clue tiers selected:** `{'t1': 2, 't2': 1, 't3': 5}`
- **Largest `w_map` updates after round:** `length_scaled` -0.45→-1.18, `revealed_fraction` +0.16→-0.20, `own_topic` +0.33→+0.01, `in_reading_set` +1.71→+1.98

## Round 4: 2026-12-28

| Persona | Solved | Off target |
|---|---:|---:|
| sports_fan | 7 of 8 | 1 |
| entertainment_fan | 7 of 8 | 1 |
| current_affairs_fan | 8 of 8 | 2 |

- **Total off-target:** `4` · **Pre-play Brier:** `0.1559` · **Cumulative observations:** `95`
- **Clue tiers selected:** `{'t1': 7, 't3': 1}`
- **Largest `w_map` updates after round:** `bias` -0.54→+0.05, `in_any_headline` +1.94→+1.61, `clue_headline_overlap` -0.10→+0.13, `in_reading_set` +1.98→+1.78

## Round 5: 2026-12-29

| Persona | Solved | Off target |
|---|---:|---:|
| sports_fan | 7 of 8 | 1 |
| entertainment_fan | 6 of 8 | 0 |
| current_affairs_fan | 3 of 8 | 2 |

- **Total off-target:** `3` · **Pre-play Brier:** `0.123` · **Cumulative observations:** `119`
- **Clue tiers selected:** `{'t1': 6, 't2': 1, 't3': 1}`
- **Largest `w_map` updates after round:** `revealed_fraction` -0.11→+0.42, `tier3` -0.82→-0.56, `length_scaled` -1.00→-1.22, `bias` +0.05→-0.17

## Frozen Unseen Evaluation Summary

- **Unseen days (`n = 3`):** `2026-12-30` to `2027-01-01`
- **Baseline (`w=0`, tier 1) → Surrogate (`w_map`, tiers 1–3 + 2-pass MC):** `2.33` → **`0.67`** off-target (`44%` → **`78%`** on-target)
- **Calibration on `sfinal`:** Brier `0.1080` vs constant base-rate `0.2066` (**BSS `+47.7%`**), coin-flip `w=0`: `0.2500`
- **OOD calibration on `sbase`:** Brier `0.1231` vs base-rate `0.1728`
- **Tier weight check:** `tier2 = 0.4862`, `tier3 = -0.5629`, `strict_monotonic = False`
