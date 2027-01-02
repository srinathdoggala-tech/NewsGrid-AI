# Engineering Decisions — NewsGrid AI (One-Page Report)

## 1. Key Choices
- **Zero-dependency Python 3.11 + strict verification:** Stdlib only (`0` pip packages). All **48/48** saved puzzles (incl. `deliverables/final-1..3.json` with compliant `puzzle_id="final-1..3"` and 14 hardened 3-arm puzzles) pass dubdub's unmodified `check_puzzle.py`. CI runs all 9 test suites, `surrogate_run.py --replay`, `retrieval_check.py`, `bench.py --fast`, `build_pdf.py`, `build_site.py`, and JS checks.
- **Date-verified Indian news (`news.py`) + isolated hard-constraint player (`player.py`):** *The Indian Express* & *The Hindu* RSS + JSON-LD (`IST`/`UTC`, 5 MB cap, retry/backoff). Personas read full articles strictly on their own topic *before* clues, headlines elsewhere, no cross-puzzle memory, no answer access, miss limits `3/4/6`, hard length + revealed-letter enforcement (**0/0** violations), AST firewall (`test_leakage.py`), and SHA-256 frozen-player lock (`fed14288786c9bad...`).
- **Creator hygiene + clue tiers + blind ambiguity gate (`creator.py`, `grid.py`):** `PER_ARTICLE = 1` (fallback `2`), cross-day disjointness, leak/lazy/taste/generic/partial-noun guards, 3 clue tiers, and a blind ambiguity check seeing only `(clue, length, headline)`. Post-audit hardening added `_leaks_alt_name`, `_is_abbreviation`, `_too_much_headline_copy`, death/bereavement terms (`dies|died|dying|obituar*`), and `family name|nickname` to `LAZY`.
- **Pure-stdlib 9-feature Bayesian surrogate (`surrogate.py`, `surrogate_run.py`):** Newton-Raphson MAP logistic regression (`w ~ N(0, 2I)`), Laplace covariance, Cholesky Thompson sampling (training), and 2-pass crossing-aware MC tier/layout selection (`frozen w_map` at test). Features: `bias`, `own_topic`, `in_reading_set`, `in_any_headline`, `tier2`, `tier3`, `length_scaled`, `revealed_fraction`, `clue_headline_overlap`.
- **Durable replay & error telemetry (`gemini.py`, `surrogate_run.py`):** `data/llm_cache/` (`486` files) + gitignored local `data/news_cache/` (avoids redistributing copyrighted articles). `python surrogate_run.py --replay` re-fits the surrogate round-by-round, recomputes all Brier/BSS/MC stats, regenerates `deliverables/final-1..3.json` & machine-written `deliverables/improvement_log.md`, and verifies `check_puzzle.py` at `$0`. New runs break down `gemini_usage.error_details` (`retried` / `fatal` / `by_type`).

## 2. What I Rejected (and Proved via Ablation)
- **Free-text LLM rules (`run.py`, `gemini-3.1-flash-lite`):** On `2026-12-30..2027-01-01` IST (27 replays/arm), stale rules regressed once ambiguity was fixed: `first` (`3H/5A`, no rules) **`0.44` (85%)**, `mix_only` (`4H/4A`) **`1.56` (67%)**, `rules_only` (`3H/5A`, `v1`) **`2.67` (26%)**, `learned` (`4H/4A`, `v1`) **`3.11` (26%)**.
- **Blind per-clue tier switching at small `n`:** Our hardened 3-arm ablation (`results/hardened_3arm/`, `Dec 27–29`) caught a critical nuance: `sbase` **`1.67` (5/9)** → **`sword` (`w_map`, tier 1 only) `1.00` (7/9, 78%)** → `sfinal` (tiers 1–3) **`1.67` (4/9)** as `tier2`/`tier3` weights flipped sign across runs (`+0.49/−0.56` → `−0.66/+0.31` at `n ≈ 120`).
- **Hard monotonic projection:** In `bench.py` (`1,500` puzzles), unconstrained MAP beat hard projection (`1.433` vs `1.458`, Brier `0.1404` vs `0.1412`).

## 3. Primary Live Evaluation (`2026-12-25..29` → `2026-12-30..2027-01-01` IST, `gemini-3.5-flash-lite`)

| Evaluation | Baseline | Learned Surrogate | Delta / Skill |
|---|---:|---:|---:|
| **Live LLM (`sbase-1..3` vs `sfinal-1..3`)** | `2.33` off · `44%` (4/9) · `6.22` avg | **`0.67` off · `78%` (7/9) · `5.67` avg** | **`−71.4%` off · `+34 pp`** (`2W/1T/0L`, `p=0.50`) |
| **Calibration (`sfinal` / `sbase` OOD vs base-rate)** | Base-rate `0.2066` / `0.1728` | **`0.1080` / `0.1231`** *(coin-flip `0.2500`)* | **BSS `+47.7%` / `+28.8%`** |
| **Non-LLM TF-IDF player (`retrieval_check.py`)** | `3.00` off · `33%` (3/9) | **`1.67` off · `56%` (5/9)** | **`−1.33` off · `+22 pp`** (cross-solver check) |
| **Synthetic `bench.py` (`1,500` 2-pass puzzles)** | `2.455` off (`6-cell: 1.852`) | **`1.433` off · `61.3%` · Brier `0.1404`** | **`−1.022` vs base · `−0.419` vs `6-cell` · BSS `+31.2%`** |

- **Per-day paired (`shared words` w/ `sbase`):** Dec 30 `8/7/8 (5) → 7/5/5 (1)` (`2/8` shared — mixes word + tier selection); Dec 31 `4/6/5 (1) → 5/7/6 (1)` (`8/8` shared — pure tier tie); Jan 1 `6/5/7 (1) → 5/6/5 (0)` (`5/8` shared). **`8/8`** unique stories each, **`0`** cross-day/train repeats.
- **Training (`sround-1..5`, `n=119`):** `6/7/6 (1, Brier 0.250)` · `4/5/6 (1, 0.124)` · `6/6/5 (0, 0.115)` · `7/7/8 (4, 0.156)` · `7/6/3 (3, 0.123)`.

## 4. Limitations, Honesty Audit & Deliverables
- **Small `n` & residual flaws in `final-1..3.json`:** `n = 3` unseen days (`CI [-4.00, 0.00]`, `p = 0.5000`); `11` transient retried errors occurred in the historical `139`-call run (prior to `error_details`). Known clues in `final-1..3`: `KANGANA`/`VIRAT` (alt-name), `KNZM` (abbrev.), `SURVE` (`"Family name"`), `MAHHI` (`"dies"` headline), `NOISE` (generic) — **all 6 caught deterministically** in our hardened `creator.py`, yielding **`0/14` violations** in `results/hardened_3arm/` (`Dec 22–29`; days `Dec 30–Jan 1` paused on daily 429 quota).
- **2-pass MC & player gap:** On `sfinal-1..3`, 2-pass and 1-pass MC both predicted `59.0%` in-band (vs `77.8%` observed) because crossing lifts rarely flipped ordering. Bullet notes beat human gist memory; only *correct* guesses lock letters.
- **Deliverables:** `deliverables/final-1..3.json` (`puzzle_id="final-1..3"`), machine-written `deliverables/improvement_log.md` (`sround-1..5`), `deliverables/play.html` (zero-server + manual playtest recorder), `REPORT.pdf` (embedded grid + chart), `results/hardened_3arm/`, `results/bench_report.json`, `results/retrieval_check.json`, `results/SHA256SUMS.json`.
