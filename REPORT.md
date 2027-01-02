# Engineering Decisions — NewsGrid AI (One-Page Report)

## 1. Key Choices
- **Zero-dependency Python 3.11 + strict verification:** Stdlib only (`0` pip packages). All **80/80** saved puzzles (incl. `deliverables/final-1..3.json`, 23 active dual-model puzzles, archived `surrogate_v1`, `surrogate_v2`, and `rule_v1`) pass dubdub's unmodified `check_puzzle.py`. CI runs **11/11** test suites (incl. AST isolation `test_player_isolation.py`), `$0` `surrogate_run.py --replay`, `retrieval_check.py`, `bench.py --fast`, `build_pdf.py`, `build_site.py`, and JS syntax checks.
- **Dual-model split + AST-isolated blind player (`player.py`):** Creator `gemini-3.5-flash-lite` != frozen blind player `gemini-3.1-flash-lite` (`player_sha256 = 9c3b419cc1c8ca72...` at `GEMINI_TEMPERATURE=0.2`). Personas read full articles strictly on their own topic *before* clues, headlines elsewhere, zero cross-puzzle memory, zero answer access, miss limits `3/4/6`, and hard length + revealed-letter enforcement (**`0/0`** errors across all 23 active puzzles).
- **Date-verified Indian news + hardened creator (`news.py`, `creator.py`, `grid.py`):** *The Indian Express* & *The Hindu* RSS + JSON-LD (`IST`). `PER_ARTICLE = 1`, cross-day disjointness, leak/alt-name/acronym/death/lazy/generic/partial-noun guards, headline-copy cap, and blind ambiguity gate. Active 23-puzzle hygiene audit: **`0`** crossing, **`0`** length, **`0`** generic, **`0`** partial-noun, **`0`** taste violations.
- **11-feature Bayesian surrogate + exact 256-state bitmask DP (`surrogate.py`, `wordfreq_in.py`):** Newton-Raphson MAP logistic regression (`w ~ N(0, 2I)`), Laplace covariance, Thompson sampling during training, and **exact 256-state bitmask DP** (zero MC variance, Python-vs-browser JS parity `4.64e-07` on `p_in_band`). Adding **`hl_solvable`** (blind headline solvability) and **`zipf_in`** (causal Indian-news DF table from `182` training-only articles, `5,882` tokens, max date `2026-12-26`) deconfounded the difficulty tiers cleanly.
- **Durable `$0` replay (`gemini.py`, `surrogate_run.py`):** `data/llm_cache/` (`894` cached responses). `python surrogate_run.py --replay` reproduces the exact dual-model `creator_model`/`player_model`, `final_w_map`, Brier/BSS, `deliverables/final-1..3.json`, and machine-written `deliverables/improvement_log.md` offline.

## 2. What I Rejected — And What Adding `hl_solvable` + `zipf_in` Fixed
- **Free-text LLM rules (`results/archive/rule_v1/`):** 4-arm ablation showed stale prose rules regressed (`first` **`0.44`**, `mix_only` `1.56`, `rules_only` `2.67`, `learned` `3.11`).
- **9-feature single-model surrogate (`results/archive/surrogate_v2/`):** Without `hl_solvable` and `zipf_in`, `tier2`/`tier3`/`length_scaled` flipped sign between Run 1 (`n=119`) and Run 2 (`n=120`), so `sword` (`1.83`) beat tier-switching `sfinal` (`2.17`).
- **Deconfounding fix (current dual-model 11-feature run, `n=120`):** Adding `hl_solvable` (**`+2.37`**) and `zipf_in` (**`+0.84`**) snapped **`tier3` sharply negative (`-2.72`)** while keeping `in_any_headline` (`+1.53`), `in_reading_set` (`+1.21`), and `revealed_fraction` (`+0.59`) rock-solid positive across all 3 runs — reversing the ablation so **full `sfinal` (`1.83`, `56%`) beat both `sbase` (`2.50`, `50%`) and `sword` (`2.83`, `39%`)**.

## 3. Primary 6-Day Dual-Model Evaluation (`2026-12-22..26` -> `2026-12-27..2027-01-01` IST)

| Evaluation | `sbase` | `sword` | `sfinal` (11-feat DP) | Stats / Skill |
|---|---:|---:|---:|---|
| **Dual-LLM (`18`/arm)** | `2.50` (`50%`, `6.56`) | `2.83` (`39%`, `5.83`) | **`1.83` (`56%`, `5.78`)** | `->sfinal -0.67 (p=0.688); sword-> -1.00` |
| **Brier (`w=0`: `0.250`)** | `0.1177` (`+18.4%`) | `0.1580` (`+19.0%`) | **`0.1548` (`+22.9%`)** | Base `0.144 / 0.195 / 0.201` |
| **Non-LLM TF-IDF (`6`d)** | `2.83` (`28%`, `5/18`) | `2.17` (`44%`, `8/18`) | **`1.17` (`72%`, `13/18`)** | **`-58.7%`** cross-solver drop |
| **Synth `bench.py` (`1,500`)** | `2.455` (`6-cell: 1.852`) | — | **`1.433` (`61.3%`, `0.140`)** | `-1.022` vs base, `+31.2%` BSS |

- **Final days off-target (`Dec 27..Jan 1`):** `sbase` `2/0/3/3/6/1`, `sword` `5/2/3/1/5/1`, **`sfinal` `2/1/2/2/2/2`**.
- **Training (`sround-1..5`, `n=120`):** `6/8/6 (2, 0.250)` · `8/8/8 (6, 0.011)` · `4/4/4 (3, 0.1865)` · `6/7/7 (2, 0.1975)` · `6/5/5 (0, 0.035)`.
- **`deliverables/final-1..3.json` (`Dec 30..Jan 1`):** `final-1` **`[3,5,5]`** · `final-2` **`[6,7,7]`** · `final-3` **`[6,6,3]`** (**`5/9 = 56%`, `0.67`/play**; `0` repeats, `0` train overlap, `0` partial nouns).

## 4. Limitations & Deliverables
- **Honest gaps:** `n = 6` unseen LLM days still yields wide CIs (`sbase -> sfinal` `[-2.17, +0.50]`, `p = 0.6875`; `sword -> sfinal` `-1.00`, `p = 0.3438`). `final-3` covers `2027-01-01` IST (valid for **2 Jan** submission; `2027-01-02` news is incomplete until midnight IST). Manual human playtests are left un-fabricated for reviewer/author scoring inside the live web UI.
- **Deliverables:** `deliverables/final-1..3.json`, `deliverables/improvement_log.md`, `deliverables/play.html` (live white **Rag Paper** workbench + exact 256-state DP Calibration Lab at `srinathdoggala-tech.github.io/NewsGrid-AI/`), `REPORT.pdf`, `results/bench_report.json`, `results/retrieval_check.json`, `results/SHA256SUMS.json`.
