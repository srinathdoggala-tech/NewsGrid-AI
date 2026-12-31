# Engineering Decisions — NewsGrid AI (One-Page Report)

## 1. Key Choices
- **Zero-dependency Python + strict verification:** Built purely on Python 3.11 stdlib. Every puzzle passes dubdub's unmodified `check_puzzle.py` before being saved, and GitHub Actions CI checks `sample_puzzle.json`, `results/final-*.json`, and all 6 offline unit test suites.
- **Key-free, date-verified Indian news grounding (`news.py`):** Fetches *The Indian Express* and *The Hindu* RSS feeds in parallel with retry/backoff, extracts Schema.org JSON-LD `NewsArticle` text (with strict `article:published_time` meta fallback), and double-checks `pubDate` and `datePublished` match `news_date` (`NEWS_TIMEZONE=UTC` default, `IST` supported). World News API remains supported when keyed. Every answer must appear verbatim in an exact article quote.
- **Hard-constraint, isolated player (`player.py`):** Each persona reads batched full articles strictly for its own topic *before* seeing clues, gets only headlines elsewhere, has no cross-puzzle memory, never sees answers, and enforces miss limits (`3`, `4`, `6`). After an earlier audit uncovered 42 crossing-letter violations and 47 wrong-length guesses, I added exact slot-length + revealed-letter validation with one constrained retry before blanking/deferring — cutting both to **0** across all 14 new puzzles.
- **Stricter creator hygiene & taste guards (`creator.py`, `grid.py`):** Code enforces own-headline-only classification, stem/substring leak blocking, lazy-word blocking, generic-noun blocking (`ARMY`, `COMPLAINT`, `CRICKETER`, `FIREPOWER`), partial proper-noun blocking (`LANKA`, `CZECH` — while allowing complete countries like `YEMEN`, `OMAN`), taste filtering across **clue + quote + headline + answer** (catching `"drugged"` and `"sexual assault"` in source titles), trailing-period normalization, and cross-day `avoid_answers` tracking (0 repeats in `final-1..3`). `REVIEW` accepts an optional separate model via `GEMINI_REVIEW_MODEL`.
- **Hybrid math + LLM learner (`learner.py`):** Faded (`0.8`) hierarchical empirical Bayes solve rates (`LEAN = 3`, `Beta(1, 1)` prior) feed an exact `(solved, streak)` DP (with optional `crossing_bonus`) to optimize the nearby 8-word mix (`2–4`/topic, `≤2` moves/round, `0..4`/kind). Gemini proposes ≤2 evidence-cited clue-rule edits; code checks evidence IDs and answer leakage, tags `result_details` (`round` vs. `practice`), reports real `wrong_guesses`/`blank_misses`, and discourages immediate rule reversal.
- **Single-model discipline (`gemini-3.1-flash-lite`):** Earlier runs hit 503/timeouts on `gemini-3.6-flash`, 20 RPD on `gemini-3-flash-preview`, and daily free-tier exhaustion on `gemini-3.5-flash-lite`. All 5 fresh learning rounds (142 calls) and all 3 unseen final days (237 calls) ran cleanly on `gemini-3.1-flash-lite` with zero model mixing.

## 2. What I Rejected
- **Unconstrained prompt self-rewriting:** Constraining learning to a versioned `{mix, rules}` object keeps every change auditable, reversible, and safe from drift.
- **Keeping neutral churn on ties:** Changes are kept only when same-day practice off-target strictly improves (or ties with lower `expected_mix_cost`).
- **Cherry-picking the unconstrained run:** My earlier unconstrained run showed a flashy −56.6% drop (`2.56 → 1.11`), *but* forensic auditing showed 42 crossing violations and 47 wrong-length guesses inflated misses. Fixing `player.py` revealed the harder, truer benchmark reported here.
- **Fake visual mockups or silently mixing models:** Every chart and puzzle SVG in `results/` and `assets/` is generated strictly from saved JSONs.

## 3. What the Creator Learned (5 Autonomous Rounds, `2026-12-23..27`)
- **R1 (`2026-12-23`, v0):** `5, 6, 5` (**0** off target, Brier **0.250**) → on target, unchanged.
- **R2 (`2026-12-24`, v0):** `6, 6, 6` (**0** off target, Brier **0.191**) → on target, unchanged.
- **R3 (`2026-12-25`, v0):** `5, 7, 5` (**1**, Brier **0.225**) → practice `8, 6, 6` (**2**) → **undone**.
- **R4 (`2026-12-26`, v0):** `7, 7, 4` (**3**, Brier **0.158**) → practice `8, 7, 8` (**5**) → **undone**.
- **R5 (`2026-12-27`, v0 → v1):** `7, 5, 4` (**2**, Brier **0.142**) → practice `7, 6, 6` (**1**) → **kept**.

Out-of-sample pre-round solve-rate **Brier score fell overall from `0.250` → `0.142` (`−43.1%`, rising briefly to `0.225` in R3)**. The validation gate rejected noisy over-corrections in R3–R4 and promoted a restrained `v1`: shifting `current_affairs/article 1→0` and `current_affairs/headline 1→2` (`4H/4A`) plus two complementary rules linking article answers to central headline entities for generalists while adding supporting full-text details for topic specialists. Hyperparameter sensitivity (`results/sensitivity.json`: `fade ∈ {0.6, 0.8, 1.0}`, `lean ∈ {1, 3, 5}`, `move_penalty ∈ {0.0, 0.02, 0.1}`, `crossing_bonus ∈ {0.0, 0.05, 0.10}`) remained stable at `2–4` headline words (expected cost `1.74–2.25`).

## 4. Did It Really Improve? (`2026-12-28..30`, Unseen Days, 27 Paired Plays Each)

| Strategy | Sports fan (avg / 5–6) | Entertainment fan | Current affairs fan | Mean off-target / puzzle | On-target rate |
|---|---|---|---|---|---|
| **First (`strategy-0`)** | 6.4 / 6 of 9 | 6.9 / 3 of 9 | 6.9 / 3 of 9 | **2.56** | **44%** (12/27) |
| **Learned (`strategy-1`)** | 6.7 / 5 of 9 | 6.8 / 2 of 9 | 6.4 / 5 of 9 | **2.00** (**−0.56, −21.8%**) | **44%** (12/27) |

- **Honest statistical verdict:** Directionally better (`−0.56` off-target/puzzle; first play each day: Dec 28 `1 vs 1`, Dec 29 `2 vs 3`, Dec 30 `3 vs 4`), **but underpowered at `n = 9` pairs** — 95% paired bootstrap CI is `[-1.33, +0.22]`, exact sign-flip **`p = 0.3438`**. Once hard constraints were enforced, puzzles became *slightly too easy* (`6.4–6.9`/8 solved) rather than too hard, showing the next learning loop needs harder clue calibration (and 10+ days).
- **Puzzle quality audit (all 14 saved puzzles):** **14/14 PASS** `check_puzzle.py`, **0** crossing violations, **0** wrong-length guesses, **0** taste flags, **0** generic answers, **0** partial proper nouns, **0** cross-day repeats in `final-1..3`, **`4/4`** own-headline matches on every final puzzle, **`7–8`** unique stories, and **`9–10`** crossings.

## 5. Evaluator-Audit Findings & Remaining Limitations
- **Cluster-correlated effect & zero give-ups:** The `n = 9` pairs are 3 replays of 3 puzzles; day-level means are Dec 28 `1.00 → 0.67` (`−0.33`), Dec 29 `1.67 → 2.00` (`+0.33`, regression), Dec 30 `5.00 → 3.33` (`−1.67`). Across all 14 puzzles, `0 / 42` plays gave up (`6.4–6.9`/8 solved on finals).
- **Rule tension & committed puzzle quirks (fixed in code for future runs; `results/` left untouched):** `v1-1` (headline-linked central entity) and `v1-2` (supporting full-text detail) pull slightly apart for a single shared clue (`learner.py` `REFLECT` now forbids conflicting rules). `SHRADDHA` repeated once between `round-2` and `final-2` (`run.py` now seeds `final()`/`ablate()` avoidance with `state["used_answers"]`). `final-2` pairs two ragas (`MALHAR`, `KAMBOJI`) with `5D` going `0/3`; `final-1` `7A`/`8A` omit subject/title names; `final-3` shares one cricket match story (`1D`/`8A`) and `5A` (`AYUSHMAAN`) had 2/3 single-letter misses (`AYUSHMANN`).
- **Player vs. human & quota limit:** Bullet notes keep exact spellings better than human gist memory, confidence-ordered passes ignore newly unlocked crossings mid-pass, and only *correct* guesses lock letters. `python run.py ablate` is ready (now with cross-day avoidance) but awaits fresh daily quota after `142` learn + `237` final HTTP attempts (including `20` transient retries). *(If submitting on Jan 3, 2027, re-run `python -u run.py final 2026-12-31 2027-01-01 2027-01-02`.)*
