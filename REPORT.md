# Engineering Decisions — Crossy (One-Page Report)

## 1. Key Choices
- **Zero-dependency Python + strict format verification:** Built purely on Python 3.11 stdlib so anyone can run it immediately. Every generated puzzle is validated inline by dubdub's unmodified `check_puzzle.py` before being saved.
- **Key-free, date-verified Indian news grounding (`news.py`):** Uses public RSS feeds from *The Indian Express* and *The Hindu* (while still supporting World News API when keyed). Each article is fetched in parallel, parsed from Schema.org JSON-LD `NewsArticle`, and accepted only if both RSS `pubDate` and page `datePublished` match the puzzle's UTC `news_date`. Every candidate answer must appear verbatim inside an exact quote extracted from its source article.
- **Consistent single-model evaluation (`gemini-3.5-flash-lite`):** Live benchmarking showed `gemini-3.6-flash` returned 503/timeouts and `gemini-3-flash-preview` hit its free-tier 20 req/day limit after 1 round. I discarded that partial run and executed all 5 learning rounds (141 calls) and all 3 unseen final days (162 calls) on a single model to avoid confounding learning with model switches.
- **Code-enforced clue hygiene (`creator.py`, `grid.py`):** Rejects exact, spaced, substring, and morphological/stem leaks (`MERGER`/`merging`, `SINGER`/`singing`), lazy quiz wording (`first name`, `surname`, `article`, `headline`), and >2 answers per story before running an editor review pass. Connected 9×9 placement maximizes crossings with a tighter bounding-box tie-breaker and bounded backtracking fallback.
- **Isolated, two-pass player (`player.py`):** Each persona reads batched full articles strictly for its own topic into memory *before* seeing clues, gets only headlines for all other topics, solves in two passes (high-confidence first, then remaining with filled letters), enforces miss limits (`3`, `4`, `6`), retains no cross-puzzle memory, and never sees answers.
- **Hybrid math + LLM learner (`learner.py`):** Separates counting from language. A faded (`0.8`) hierarchical empirical Bayes model estimates per-(persona, topic/place) solve rates; an exact DP over `(solved, streak)` states picks the nearby 8-word mix minimizing expected off-target distance (within 2–4 words/topic and ≤2 moves/round). Gemini proposes ≤2 clue-rule edits grounded in real word IDs; code strips invalid or puzzle-specific rules. Changes are tested on a same-day practice puzzle and kept only if off-target distance improves (or ties with lower expected cost).

## 2. What I Rejected
- **Unconstrained LLM self-rewriting:** Letting an LLM rewrite the entire creator prompt risks drift, overfitting to one day's stories, and unexplainable regressions. Constraining learning to a versioned `{mix, rules}` object (`strategy.json`) keeps every change auditable and reversible.
- **Reusing the same day's articles as unseen eval:** Learning runs chronologically on `2026-12-23..27`; final evaluation runs strictly forward-in-time on unseen days `2026-12-28..30` (including the day before today, `2026-12-31`), paired against `strategy-0` with 3 repeats per puzzle.
- **Keeping neutral churn on ties:** Accepting any edit with `after <= before` drifts randomly; adding the expected off-target tie-break keeps changes only when calibrated cost improves.
- **Storing copyrighted articles or silently mixing models:** News bodies stay in memory only, and daily-quota errors fail loudly instead of silently switching models mid-experiment.

## 3. What the Creator Learned (5 Autonomous Rounds, `2026-12-23..27`)
Starting from `strategy-0` (`3/8` headline + `5/8` article, no rules), the loop ran end-to-end with zero manual edits:
- **R1 (`2026-12-23`, v0 → kept v0):** `5, 6, 4` (off target **1**, Brier **0.250**). Practice scored **2** off target → **undone**.
- **R2 (`2026-12-24`, v0 → v1):** `2, 4, 4` (**5**, Brier **0.235**). Shifted `sports/article` and `entertainment/article` to `current_affairs/headline` and focused article clues on primary subjects. Practice: `5, 6, 6` (**0**) → **kept**.
- **R3 (`2026-12-25`, v1 → v2):** `3, 4, 5` (**3**, Brier **0.144**). Moved to 6 headline words (`sports/headline` 1→3). Practice: `5, 4, 5` (**1**) → **kept**.
- **R4 (`2026-12-26`, v2 → v3):** `7, 6, 7` (**2**, Brier **0.147**). Overshot too easy; dialed back headline words and made headline clues subtler. Practice: `6, 5, 5` (**0**) → **kept**.
- **R5 (`2026-12-27`, v3 → v4):** `3, 6, 4` (**3**, Brier **0.175**). Subtle headline clues over-corrected; stabilized at **`6/8` headline** (`2+1+3`), **`2/8` article** (`1+1+0`), and 1 rule: *"Make article-level clues focus directly on the central subject of the story rather than side details, and make headline-level clues straightforward to ensure reliable solves."* Practice: `5, 4, 4` (**2**) → **kept**.

Notice the **economic intuition** the math discovered on its own: giving `current_affairs` 3 headline words stops the impatient `sports_fan` (limit 3) and `entertainment_fan` (limit 4) from hitting early give-ups, while keeping 1 article word each in `sports` and `entertainment` preserves difficulty calibration. Out-of-sample solve-rate **Brier score improved from `0.250` → `0.144–0.175`**.

## 4. Did It Really Improve? (`2026-12-28..30`, Unseen Days, 27 Paired Plays Each)

| Strategy | Sports fan (avg / on 5–6) | Entertainment fan | Current affairs fan | Mean off-target / puzzle | On-target rate |
|---|---|---|---|---|---|
| **First (`strategy-0`)** | 4.1 / 3 of 9 | 6.1 / 6 of 9 | 4.6 / 4 of 9 | **2.56** | **48%** (13/27) |
| **Learned (`strategy-4`)** | 4.8 / 6 of 9 | 5.0 / 5 of 9 | 5.3 / 6 of 9 | **1.11** (**−1.45, −56.6%**) | **63%** (17/27, **+15 pp**) |

On the first play of each unseen day, learned beat baseline every single day: Dec 28 **`0` vs `1`**, Dec 29 **`2` vs `4`**, Dec 30 **`1` vs `2`** off target. All 3 final puzzles achieved `leak_free_rate = 1.0`, `non_lazy_rate = 1.0`, `8–10` crossings, `7` unique stories, and `6/6` own-headline matches. Sample size is small (3 days × 3 repeats), so noise remains — e.g., `final-2` scored `5, 4, 4` and `final-3` gave `sports_fan` 4 with a give-up — yet every persona's mean moved into or right up to 5–6.

## 5. Where the Player Is Unlike a Real Person (and Real Flaws Observed)
- **Violates crossing letters:** Across 16 committed puzzles (374 attempts, 323 non-empty guesses), 42 crossing-letter violations and 47 wrong-length guesses occurred. In the 3 final puzzles: `final-1` `sports_fan` & `current_affairs_fan` guessed `NIA` (3) for `5A` (`ARMY`, 4) when `1D` (`CUBA`) had fixed `A` at position 0 and `4D` (`HOMBALE`) had fixed `M` at position 2; `final-2` `sports_fan` & `entertainment_fan` guessed `RECITAL` for `7A` (`CONCERT`) when `1D` (`COMPLAINT`) had fixed `N` at position 3; `final-3` `entertainment_fan` guessed `IRAN` for `6D` (`CUBA`) when `6A` (`CROREPATI`) had fixed `C` at position 0. The player now enforces constraints with one retry (fixed in `player.py`).
- **Wrong-length guesses:** 47 guesses had incorrect length (8 in final-1..3), e.g., `KIREN` (5) for `RIJIJU` (6, twice), `SRILANKA` (8) for `LANKA` (5), `KAUNBANE` (8) for `CROREPATI` (9), `CZECHIA` (7) for `CZECH` (5). Now rejected by constraint checker.
- **Imperfect entity disambiguation:** Ambiguity proxy `0.55–1.00`: `SRILANKA`/`LANKA`, `KIREN`/`RIJIJU`, `CZECHIA`/`CZECH`, `RECITAL`/`CONCERT`, `VIRAT`/`KOHLI`/`ROHIT`, `IRAN`/`CUBA` (same headline). Clues need disambiguation hints.
- **LLM memory vs. human forgetting:** Structured bullet notes preserve exact names; humans remember gist and solve opportunistically via new crossings, not just confidence ordering.
- **Limitations & next step:** Widen clue disambiguation (synonyms, role context), validate candidate rules on a *separate* held-out day (not same-day practice), run 10+ days for rule stability. *(If submitting on Jan 3, 2027, re-run `python run.py final 2026-12-31 2027-01-01 2027-01-02`.)*
