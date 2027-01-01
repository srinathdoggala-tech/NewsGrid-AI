# Engineering Decisions — NewsGrid AI (One-Page Report)

## 1. Key Choices
- **Zero-dependency Python + strict verification:** Python 3.11 stdlib only. Every puzzle passes dubdub's unmodified `check_puzzle.py` before saving, and GitHub Actions CI validates all 20 saved puzzles, all 7 offline suites (including mocked `test_run_e2e.py`), and dashboard JS syntax.
- **Key-free, date-verified Indian news (`news.py`):** Fetches *The Indian Express* and *The Hindu* RSS feeds concurrently (5 MB cap, retry/backoff), extracts JSON-LD `NewsArticle` text (with `article:published_time` fallback), and enforces exact `published_date == news_date` (`UTC` default, `IST` supported for Indian dailies). Default `run.py` dates roll automatically to the latest 8 completed days.
- **Hard-constraint, isolated player (`player.py`):** Reads full articles only for its primary topic *before* seeing clues, headlines elsewhere, zero cross-puzzle memory, never sees answers, stops at miss limits (`3`, `4`, `6`). Exact slot-length + revealed-letter enforcement with one constrained retry cut crossing and length violations to **0 / 0** across all 20 puzzles.
- **Creator hygiene + blind ambiguity gate (`creator.py`, `grid.py`):** Enforces own-headline classification, stem/substring leak checks, generic/partial-noun filters, taste checks across clue+quote+headline+answer, **`PER_ARTICLE = 1`** (fallback to `2` if packing fails), cross-round/day `avoid_answers`, and a **blind ambiguity solver** seeing only `(clue, length, headline)` *without* the target answer.
- **Hybrid math + LLM learner (`learner.py`):** Faded (`0.8`) hierarchical empirical Bayes solve rates (`LEAN = 3`, `Beta(1, 1)` prior) feed an exact `(solved, streak)` DP to choose the nearby 8-word mix (`2–4`/topic, `≤2` moves/round, `0..4`/kind). Gemini proposes ≤2 consistent, evidence-cited clue-rule edits (`REFLECT` forbids conflicting rules for one shared clue).
- **Single-model discipline & safe client (`gemini.py`):** Header auth, key redaction, 2 MB cap, retry/backoff, quota fail-fast, all current runs on `gemini-3.1-flash-lite` (`calls` tracks HTTP attempts incl. transient retries).

## 2. What I Rejected
- **Unconstrained prompt self-rewriting:** Versioned `{mix, rules}` keeps every edit auditable, bounded, and reversible.
- **Hiding negative or weaker results:** After an earlier unconstrained run showed `−56.6%` (`2.56 → 1.11`), auditing caught 42/47 constraint errors. Fixing constraints dropped the old-creator delta to `−21.8%` (`p = 0.3438`), and upgrading the creator (`PER_ARTICLE = 1` + blind ambiguity check) exposed that stale `v1` actually **regressed** `0.44 → 3.11` (`p = 0.0039`). Both findings stay on the record.
- **Neutral churn on ties:** Gate keeps edits only when practice off-target strictly improves (or ties with lower `expected_mix_cost`).

## 3. What the Creator Learned (`2026-12-23..27`, Pre-Blind-Check Creator)
- **R1 (`2026-12-23`, v0):** `5, 6, 5` (**0** off, Brier **0.250**) → on target.
- **R2 (`2026-12-24`, v0):** `6, 6, 6` (**0** off, Brier **0.191**) → on target.
- **R3 (`2026-12-25`, v0):** `5, 7, 5` (**1**, Brier **0.225**) → practice `8, 6, 6` (**2**) → **undone**.
- **R4 (`2026-12-26`, v0):** `7, 7, 4` (**3**, Brier **0.158**) → practice `8, 7, 8` (**5**) → **undone**.
- **R5 (`2026-12-27`, v0 → v1):** `7, 5, 4` (**2**, Brier **0.142**) → practice `7, 6, 6` (**1**) → **kept**.

Pre-round Brier fell overall `0.250 → 0.142` (`−43.1%`, rising to `0.225` in R3). `v1` shifted `current_affairs/article 1→0` and `headline 1→2` (`4H/4A`) and added `v1-1` (headline-linked central entity) + `v1-2` (supporting full-text detail).

## 4. Did It Improve? — Unseen Evaluation & 4-Arm Ablation (`2026-12-30..2027-01-01` IST)

| Arm | Mix | Rules | Mean off-target | On-target rate | Mean solved |
|---|---|---|---:|---:|---:|
| **`first`** (`baseline-1..3`) | `v0` (`3H/5A`) | none | **`0.44`** | **`85%` (23/27)** | `5.82` |
| **`mix_only`** | `v1` (`4H/4A`) | none | **`1.56`** | **`67%` (18/27)** | `6.22` |
| **`rules_only`** | `v0` (`3H/5A`) | `v1` | **`2.67`** | **`26%` (7/27)** | `5.96` |
| **`learned`** (`final-1..3`) | `v1` (`4H/4A`) | `v1` | **`3.11`** | **`26%` (7/27)** | `7.04` |

- **Verdict — No, `v1` regressed, and the ablation proves why:** Delta (`learned − first`) = **`+2.67`** (`CI [+2.00, +3.22]`, exact sign-flip **`p = 0.0039`**, `n = 9` replay pairs; day-level `n = 3`: Dec 30 `0.33 → 2.33`, Dec 31 `0.00 → 2.33`, Jan 1 `1.00 → 4.67`). Adding `PER_ARTICLE = 1` + the blind ambiguity gate lifted **baseline `v0` straight to `85%` on-target (`6.1 / 5.7 / 5.7`)**. Stale `v1` — trained *before* those guards with conflicting rules `v1-1`/`v1-2` — caused **`+2.23`** regression from rules alone (`rules_only = 2.67`, `26%`) and **`+1.12`** from the mix shift (`mix_only = 1.56`, `67%`).
- **Quality audit (all 20 saved puzzles):** **20/20 PASS** `check_puzzle.py`, **0/0** crossing & length errors, **0/0/0** taste/generic/partial flags, **8/8** unique stories on every `final-1..3`, **0** cross-round or cross-day repeats, **`1/60`** real give-up (`mix_only-3`, `sports_fan` `5/8`).

## 5. Where the Player Differs from Humans, New Upgrades & Next Steps
- **Upgrades added after competitive benchmarking (pure stdlib, 0 deps):** 9-feature Bayesian logistic regression (`surrogate.py`: Newton MAP + Laplace + Thompson sampling + crossing-aware MC), 3 clue tiers per candidate word (`creator.py`), content-addressed LLM replay cache (`data/llm_cache/`, `LLM_CACHE_MODE=auto|replay`), AST zero-leakage firewall (`test_leakage.py`), SHA-256 frozen-player lock (`player_fingerprint()`), `results/SHA256SUMS.json`, standalone zero-server `deliverables/play.html`, and 1-page stdlib `REPORT.pdf`.
- **100-reader × 5-seed synthetic benchmark (`bench.py`, 1,500 eval puzzles, `$0`):** off-target **`2.377 → 1.581` (−0.795)**, in-band **`42.8% → 62.4%` (+19.6 pp)**, Brier **`0.2500 → 0.1389` (−44.5%)**. *(Live `surrogate_run.py` hit `gemini-3.1-flash-lite`'s daily free-tier cap after ~500 calls already spent on `final` + `ablate` today; ready to run cleanly on quota reset.)*
- **Player vs. human & submission note:** Bullet notes retain exact spellings better than gist memory; confidence-ordered passes ignore newly unlocked crossings mid-pass; only *correct* guesses lock letters. `final-2` has minor polish flaws (`TEENAGER`, `KAUN`). `final-3.json` covers `2027-01-01` IST (valid for submitting Jan 2; if sending Jan 3, re-run `NEWS_TIMEZONE=IST python -u run.py final 2026-12-31 2027-01-01 2027-01-02`).
