# Engineering Decisions — NewsGrid AI (One-Page Report)

## 1. Key Choices
- **Zero-dependency Python 3.11 + strict verification:** Stdlib only (`0` pip packages). Every saved puzzle (**31/31**) passes dubdub's unmodified `check_puzzle.py`; GitHub Actions CI checks all 31 puzzles, 9 offline test suites (incl. `test_leakage.py`, `test_surrogate.py`, `test_run_e2e.py`), `bench.py --fast`, `REPORT.pdf`, `deliverables/play.html`, and dashboard JS syntax.
- **Date-verified Indian news (`news.py`) + isolated hard-constraint player (`player.py`):** Fetches *The Indian Express* and *The Hindu* RSS + JSON-LD (5 MB cap, retry/backoff, `IST`/`UTC` support). Personas read full articles strictly for their own topic *before* clues, headlines elsewhere, zero memory across puzzles, zero answer access, miss limits `3/4/6`, exact length + revealed-letter enforcement (**0/0** violations across all 31 puzzles), AST-verified isolation (`test_leakage.py`), and SHA-256 frozen-player lock (`fed14288786c9bad...`).
- **Creator hygiene + clue tiers + blind ambiguity gate (`creator.py`, `grid.py`):** `PER_ARTICLE = 1` (fallback `2`), cross-round/day disjointness, leak/lazy/taste/generic/partial-noun guards, 3 clue tiers (`direct` / `paraphrase` / `body-detail`), and a blind ambiguity check seeing only `(clue, length, headline)` *without* the target answer.
- **Pure-stdlib 9-feature Bayesian surrogate (`surrogate.py`, `surrogate_run.py`):** Replaces fragile free-text rule prompts with damped Newton-Raphson MAP logistic regression (`w ~ N(0, 2I)`), Laplace covariance, Cholesky Thompson sampling (training), and crossing-aware MC tier/layout selection (`frozen w_map` at test). Features: `bias`, `own_topic`, `in_reading_set`, `in_any_headline`, `tier2`, `tier3`, `length_scaled`, `revealed_fraction`, `clue_headline_overlap`.
- **Reproducible `$0` replay cache (`gemini.py`):** Content-addressed `data/llm_cache/` (`224` files, `441.9 KB`, `LLM_CACHE_MODE=auto|record|replay`), header auth, redaction, 2 MB cap, retry/backoff, quota fail-fast.

## 2. What I Rejected (and Proved Why via Ablation)
- **Unconstrained prompt rewriting & free-text rules:** Our completed 4-arm ablation on `gemini-3.1-flash-lite` (`2026-12-30..2027-01-01` IST) proved why free-text LLM rules fail once ambiguity is removed: `first` (`3H/5A`, no rules) **`0.44` (85%)**, `mix_only` (`4H/4A`) **`1.56` (67%)**, `rules_only` (`3H/5A`, `v1` rules) **`2.67` (26%)**, `learned` (`4H/4A`, `v1` rules) **`3.11` (26%)**. Replacing free-text rules with Bayesian clue-tier selection solved the regression directly.
- **Cherry-picking earlier unconstrained runs:** Earlier `−56.6%` (`2.56 → 1.11`) hid 42/47 player constraint errors; keeping all audits visible builds trust.

## 3. Live Bayesian Surrogate Training (`2026-12-25..29` IST, `gemini-3.5-flash-lite`, `temp=0.2`)
- `sround-1` (`Dec 25`): `6/7/6` (`off=1`, pre-Brier **`0.250`**, `n=24`) · `sround-2` (`Dec 26`): `4/5/6` (`off=1`, **`0.124`**, `n=47`)
- `sround-3` (`Dec 27`): `6/6/5` (**`off=0`**, **`0.115`**, `n=71`) · `sround-4` (`Dec 28`): `7/7/8` (`off=4`, **`0.156`**, `n=95`) · `sround-5` (`Dec 29`): `7/6/3` (`off=3`, **`0.123`**, `n=119`)
- **Learned `w_map`:** `in_reading_set +1.90`, `in_any_headline +1.67`, `length_scaled −1.22`, `tier3 −0.56`, `tier2 +0.49`, `revealed_fraction +0.42`, `clue_headline_overlap +0.31`, `own_topic +0.06`, `bias −0.17`.

## 4. Did It Improve? — Live Unseen Paired Evaluation (`2026-12-30..2027-01-01` IST) & 1,500-Puzzle Bench

| Evaluation | Baseline | Learned Surrogate | Delta |
|---|---:|---:|---:|
| **Live LLM (`sbase-1..3` vs `sfinal-1..3`, 3 unseen days)** | `2.33` off · `44%` (4/9) · `6.22` avg · Brier `0.2500` | **`0.67` off · `78%` (7/9) · `5.67` avg · Brier `0.1080`** | **`−71.4%` off · `+34 pp` · `−56.8%` Brier** |
| **Synthetic `bench.py` (100 readers × 5 seeds, 1,500 puzzles)** | `2.377` off · `42.8%` in-band · Brier `0.2500` | **`1.581` off · `62.4%` in-band · Brier `0.1389`** | **`−0.795` off · `+19.6 pp` · `−44.5%` Brier** |

- **Per-day live paired scores (`2W/1T/0L`):** Dec 30 `8/7/8 (5) → 7/5/5 (1)`; Dec 31 `4/6/5 (1) → 5/7/6 (1)`; Jan 1 `6/5/7 (1) → 5/6/5 (0)`.
- **Quality (`sfinal-1..3`):** **`8/8`** unique stories each, **`0`** cross-day/cross-round repeats, **`0/0/0/0/0`** violations across all **31/31** puzzles.

## 5. Limitations, Human-vs-LLM Gap & Reproducibility
- **Stats & small-sample quirks:** Live `n = 3` days (`p = 0.5000`, `CI [-4.00, 0.00]`) is directional, reinforced by `bench.py` (`1,500` puzzles). `tier2` weight skewed `+0.49` on `n = 119`. Minor clue flaws noted openly: `sfinal-1` `KANGANA`/`VIRAT` mention surnames; `sfinal-2` `KNZM` (abbrev.) & `SURVE` (`"Family name"` bypassed `\bsurname\b`); `sfinal-3` `NOISE` (generic).
- **Player vs. human:** Bullet notes keep exact spellings better than gist memory; confidence-ordered passes skip newly unlocked crossings mid-pass; only *correct* guesses lock letters.
- **Deliverables:** `results/sfinal-1..3.json` (and original `final-1..3.json`), `results/surrogate_eval.md`, `results/ablation.md`, `results/improvement_log.md`, `results/SHA256SUMS.json`, zero-server `deliverables/play.html`, and `REPORT.pdf`. *(For Jan 3 submission, shift final dates to `2026-12-31..2027-01-02`.)*
