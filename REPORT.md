# Engineering Decisions — NewsGrid AI (One-Page Report)

## 1. Key Choices
- **Zero-dependency Python 3.11 + strict verification:** Stdlib only (`0` pip packages). All **57/57** saved puzzles (incl. `deliverables/final-1..3.json` with compliant `puzzle_id="final-1..3"`, 23 active hardened puzzles, 11 archived `surrogate_v1`, 20 archived `rule_v1`) pass dubdub's unmodified `check_puzzle.py`. CI runs **10/10** test suites, `surrogate_run.py --replay`, `retrieval_check.py`, `bench.py --fast`, `build_pdf.py`, `build_site.py`, and JS checks.
- **Date-verified Indian news (`news.py`) + isolated hard-constraint player (`player.py`):** *The Indian Express* & *The Hindu* RSS + JSON-LD (`IST`/`UTC`, 5 MB cap, retry/backoff). Personas read full articles strictly on their own topic *before* clues, headlines elsewhere, zero cross-puzzle memory, zero answer access, miss limits `3/4/6`, hard length + revealed-letter enforcement (**0/0** violations), AST firewall (`test_leakage.py`), and SHA-256 frozen-player lock (`fed14288786c9bad...`).
- **Hardened creator hygiene (`creator.py`, `grid.py`):** `PER_ARTICLE = 1`, cross-day disjointness, leak/lazy/taste/generic/partial-noun guards, blind ambiguity gate, plus `_leaks_alt_name`, `_is_abbreviation`, death/bereavement terms (`dies|died|dying|obituar*`), expanded `LAZY` (`family name|nickname`), and `_too_much_headline_copy`. Result: **`0 / 23` filter violations** across the entire active 6-day hardened run.
- **Pure-stdlib Bayesian surrogate + Stage-A/B optimizer + causal Indian-news Zipf (`surrogate.py`, `wordfreq_in.py`):** Newton-Raphson MAP logistic regression (`w ~ N(0, 2I)`), Laplace covariance, Cholesky Thompson sampling (training), 2-pass crossing-aware MC, Stage-A Poisson-Binomial normal approximation screening up to 24 layouts → Stage-B 300-rollout MC on top 6, and `wordfreq_in.py` (causal integer-DF table from `182` training-only articles, `5,882` tokens, zero US bias, zero article text).
- **Durable replay, telemetry & clean archive (`gemini.py`, `surrogate_run.py`, `results/archive/`):** `data/llm_cache/` (`578` files) + gitignored local `data/news_cache/`. `python surrogate_run.py --replay` re-fits the surrogate round-by-round, recomputes Brier/BSS/MC, regenerates `deliverables/final-1..3.json` & machine-written `deliverables/improvement_log.md`, and checks `check_puzzle.py` at `$0`. Active `results/` holds only the winning 6-day run; prior runs are cleanly archived in `results/archive/`.

## 2. What I Rejected — And What Doubling `n = 3 → 6` Taught Me
- **Free-text LLM rules (`results/archive/rule_v1/`):** 4-arm ablation on `gemini-3.1-flash-lite` proved stale rules regressed once ambiguity was fixed: `first` (`3H/5A`) **`0.44` (85%)**, `mix_only` **`1.56` (67%)**, `rules_only` **`2.67` (26%)**, `learned` **`3.11` (26%)**.
- **Blind per-clue tier switching at `n ~ 120`:** Doubling unseen days (`n = 3 → 6`) and isolating words vs. tiers revealed the core finding: **`sword` (surrogate layout/word selection + tier 1 only) beat both `sbase` (`2.50 → 1.83`, `−26.7%`) and tier-switching `sfinal` (`2.17`)**, while `tier2`/`tier3` and `length_scaled` flipped sign across independent runs (`+0.49/−0.56/−1.22` → `−0.70/+0.26/+0.96`). In contrast, `in_any_headline` (`+1.67/+1.63`), `in_reading_set` (`+1.90/+1.07`), `revealed_fraction` (`+0.42/+0.64`), and `clue_headline_overlap` (`+0.31/+0.36`) stayed robustly positive across both runs!
- **Hard monotonic projection:** In `bench.py` (`1,500` puzzles), unconstrained MAP beat hard projection (`1.433` vs `1.458`, Brier `0.1404` vs `0.1412`).

## 3. Primary 6-Day Hardened Evaluation (`2026-12-22..26` → `2026-12-27..2027-01-01` IST, `gemini-3.5-flash-lite`)

| Evaluation | `sbase` | `sword` | `sfinal` | Stats / Skill |
|---|---:|---:|---:|---|
| **Live 6-day LLM (`18`/arm)** | `2.50` (`44%`, `5.67`) | **`1.83` (`50%`, `6.11`)** | `2.17` (`39%`, `5.44`) | `->sword -0.67 (p=0.625); ->sfinal -0.33 (p=0.875)` |
| **OOD Brier (`w=0`: `0.250`)** | **`0.1461` (`+27.8%`)** | `0.1623` (`+8.6%`) | `0.1947` (`+10.5%`) | Base `0.202 / 0.178 / 0.217` (tier-1 ~2.6× sharper) |
| **Non-LLM TF-IDF (`6` days)** | `1.83` (`50%`, 9/18) | `2.17` (`44%`, 8/18) | `1.83` (`50%`, 9/18) | `n=6` null (`v1` `n=3`: `3.00 -> 1.67`) |
| **Synth `bench.py` (`1,500`)** | `2.455` (`6-cell: 1.852`) | — | **`1.433` (`61.3%`, `0.140`)** | `-1.022` vs base, `-0.419` vs `6-cell`, `+31.2%` |

- **Per-day off-target (`Dec 27..Jan 1`):** `sbase` `2/1/2/3/1/6`; **`sword` `2/1/0/4/2/2`**; `sfinal` `2/2/1/5/1/2`. **`0`** cross-day repeats, **`0`** train/final overlap, **`0/23`** filter violations, **`14/14`** transient `ConnectionError`s retried (**`0` fatal**).
- **Training (`sround-1..5`, `n=120`):** `6/6/6 (0, 0.250)` · `8/8/8 (6, 0.043)` · `4/4/4 (3, 0.229)` · `8/7/6 (3, 0.320)` · `4/5/4 (2, 0.213)`.
- **Prior pre-hardening archive (`results/archive/surrogate_v1/`, `n=3`):** `2.33 → 0.67` (`44% → 78%`, `BSS +47.7%`) — kept openly to show why `n=3` overstates effects vs `n=6`.

## 4. Limitations, Player Gap & Deliverables
- **Residual polish & sample size:** `n = 6` days still yields wide CIs (`sword` `[-2.33, +0.67]`, `p = 0.625`); `deliverables/final-1..3.json` (`sfinal-4..6`, `Dec 30–Jan 1`) eliminated all 6 prior defects (`KANGANA`/`VIRAT`, `KNZM`, `SURVE`, `MAHHI`, `NOISE`), with minor partial place names (`CAPE` in `final-1`, `ANGELES` in `final-2`) noted openly. Bullet notes beat human gist memory; only *correct* guesses lock letters.
- **Deliverables:** `deliverables/final-1..3.json` (`puzzle_id="final-1..3"`), `deliverables/improvement_log.md`, `deliverables/play.html` (live at `srinathdoggala-tech.github.io/NewsGrid-AI/`), `deliverables/README.md`, `REPORT.pdf`, `results/bench_report.json`, `results/retrieval_check.json`, `results/SHA256SUMS.json`.
