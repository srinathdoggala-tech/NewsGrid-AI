# Improvement Log — Bayesian Surrogate + Clue-Tier Creator

Written automatically by `surrogate_run.py`. Target: each persona solves **5 or 6 of 8** words (`off_target = 0` is perfect).
Model: `gemini-3.5-flash-lite` · Player SHA-256: `fed14288786c9bad...` · Prior: `w ~ N(0, 2I)`

Each round evaluates on a brand-new day *before* fitting `w_map` on that round's observations (strictly out-of-sample pre-play Brier).

## Round 1: 2026-12-22

| Persona | Solved | Off target |
|---|---:|---:|
| sports_fan | 6 of 8 | 0 |
| entertainment_fan | 6 of 8 | 0 |
| current_affairs_fan | 6 of 8 | 0 |

- **Total off-target:** `0` · **Pre-play Brier:** `0.25` · **Cumulative observations:** `24`
- **Clue tiers selected:** `{'t1': 8}`
- **Largest `w_map` updates after round:** `length_scaled` +0.00→+1.33, `own_topic` +0.00→+1.20, `in_reading_set` +0.00→+1.18, `in_any_headline` +0.00→+0.72

## Round 2: 2026-12-23

| Persona | Solved | Off target |
|---|---:|---:|
| sports_fan | 8 of 8 | 2 |
| entertainment_fan | 8 of 8 | 2 |
| current_affairs_fan | 8 of 8 | 2 |

- **Total off-target:** `6` · **Pre-play Brier:** `0.0432` · **Cumulative observations:** `48`
- **Clue tiers selected:** `{'t2': 1, 't3': 7}`
- **Largest `w_map` updates after round:** `tier3` +0.00→+1.47, `in_any_headline` +0.72→+0.95, `tier2` +0.00→+0.18, `in_reading_set` +1.18→+1.35

## Round 3: 2026-12-24

| Persona | Solved | Off target |
|---|---:|---:|
| sports_fan | 4 of 8 | 1 |
| entertainment_fan | 4 of 8 | 1 |
| current_affairs_fan | 4 of 8 | 1 |

- **Total off-target:** `3` · **Pre-play Brier:** `0.2294` · **Cumulative observations:** `72`
- **Clue tiers selected:** `{'t1': 6, 't2': 2}`
- **Largest `w_map` updates after round:** `in_any_headline` +0.95→+2.84, `bias` -0.58→-1.61, `tier2` +0.18→-0.83, `own_topic` +1.15→+0.21

## Round 4: 2026-12-25

| Persona | Solved | Off target |
|---|---:|---:|
| sports_fan | 8 of 8 | 2 |
| entertainment_fan | 7 of 8 | 1 |
| current_affairs_fan | 6 of 8 | 0 |

- **Total off-target:** `3` · **Pre-play Brier:** `0.3196` · **Cumulative observations:** `96`
- **Clue tiers selected:** `{'t1': 8}`
- **Largest `w_map` updates after round:** `bias` -1.61→-0.41, `in_any_headline` +2.84→+1.68, `revealed_fraction` -0.12→+0.91, `length_scaled` +1.61→+0.70

## Round 5: 2026-12-26

| Persona | Solved | Off target |
|---|---:|---:|
| sports_fan | 4 of 8 | 1 |
| entertainment_fan | 5 of 8 | 0 |
| current_affairs_fan | 4 of 8 | 1 |

- **Total off-target:** `2` · **Pre-play Brier:** `0.2131` · **Cumulative observations:** `120`
- **Clue tiers selected:** `{'t1': 6, 't2': 1, 't3': 1}`
- **Largest `w_map` updates after round:** `tier3` +1.14→+0.26, `own_topic` +0.04→+0.46, `clue_headline_overlap` -0.05→+0.36, `revealed_fraction` +0.91→+0.64

## Frozen Unseen Evaluation Summary

- **Unseen days (`n = 6`):** `2026-12-27` to `2027-01-01`
- **Baseline (`w=0`, tier 1) → Surrogate (`w_map`, tiers 1–3 + 2-pass MC):** `2.50` → **`2.17`** off-target (`44%` → **`39%`** on-target)
- **Calibration on `sfinal`:** Brier `0.1947` vs constant base-rate `0.2174` (**BSS `+10.5%`**), coin-flip `w=0`: `0.2500`
- **OOD calibration on `sbase`:** Brier `0.1461` vs base-rate `0.2023`
- **Tier weight check:** `tier2 = -0.696`, `tier3 = 0.2647`, `strict_monotonic = False`

### 3-Arm Live Ablation (Word Selection vs. Tier Selection)

| Arm | Mean off-target | On-target rate | Mean solved |
|---|---:|---:|---:|
| `sbase` (`w=0`, tier 1) | 2.50 | 44% | 5.67 |
| `sword` (`w_map`, tier 1 only) | 1.83 | 50% | 6.11 |
| `sfinal` (`w_map`, tiers 1–3) | **2.17** | **39%** | **5.44** |
