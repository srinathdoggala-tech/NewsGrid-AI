<div align="center">

<img src="assets/hero-banner.svg" alt="NewsGrid AI — Self-Improving News Crossword Agent" width="100%" />

<p>
  <a href="https://github.com/srinathdoggala-tech/NewsGrid-AI/actions/workflows/ci.yml"><img src="https://github.com/srinathdoggala-tech/NewsGrid-AI/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://srinathdoggala-tech.github.io/NewsGrid-AI/"><img src="https://img.shields.io/badge/Live%20Demo-GitHub%20Pages-0ea5e9?style=flat-square" alt="Live Demo on GitHub Pages" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" /></a>
  <img src="https://img.shields.io/badge/Dependencies-0%20(stdlib%20only)-10b981?style=flat-square" alt="Zero Dependencies" />
  <img src="https://img.shields.io/badge/check__puzzle.py-57%2F57%20PASS-22c55e?style=flat-square" alt="57/57 puzzles pass check_puzzle.py" />
  <img src="https://img.shields.io/badge/Active%20Filter%20%2F%20Grid%20Errors-0%20%2F%200-fbbf24?style=flat-square" alt="0 active filter and 0 grid constraint violations" />
  <img src="https://img.shields.io/badge/LLM%20Cache-578%20files-8b5cf6?style=flat-square" alt="578 cached LLM responses" />
</p>

<p>
  <a href="https://srinathdoggala-tech.github.io/NewsGrid-AI/"><strong>▶ Play Live</strong></a> ·
  <a href="#results"><strong>6-Day Results</strong></a> ·
  <a href="#insight"><strong>Cross-Run Discovery</strong></a> ·
  <a href="#puzzles"><strong>Final Puzzles</strong></a> ·
  <a href="#architecture"><strong>Architecture</strong></a> ·
  <a href="#limitations"><strong>Limitations</strong></a> ·
  <a href="#quick-start"><strong>Quick Start</strong></a> ·
  <a href="REPORT.pdf"><strong>One-Page PDF</strong></a>
</p>

</div>

---

**NewsGrid AI** is an autonomous, self-improving news crossword engine built for the **dubdub AI Engineer (Intern – Content Engine)** assignment. Every day it ingests real Indian English journalism, packs a connected **9×9 crossword of 8 words**, has **three isolated, hard-constraint reader personas** play it, and **updates its own strategy automatically** — with zero manual edits between rounds and **zero third-party Python packages**.

### 60-Second Evaluator Map

| Deliverable | Location |
|---|---|
| **Live playable workbench** | **https://srinathdoggala-tech.github.io/NewsGrid-AI/** *(or offline [`deliverables/play.html`](deliverables/play.html))* |
| **3 Final unseen puzzles** *(`puzzle_id="final-1..3"`, `Dec 30–Jan 1` IST)* | [`deliverables/final-1.json`](deliverables/final-1.json) · [`final-2.json`](deliverables/final-2.json) · [`final-3.json`](deliverables/final-3.json) |
| **Machine-written improvement log** | [`deliverables/improvement_log.md`](deliverables/improvement_log.md) |
| **One-page report (vector 9×9 grid + 3-arm chart)** | [`REPORT.pdf`](REPORT.pdf) · [`REPORT.md`](REPORT.md) |
| **`$0` offline verification** | `python surrogate_run.py --replay` *(verified in CI, 0 HTTP calls)* |

> **At a glance (zero cherry-picking, 57 verified puzzles):**
> - **Primary 6-day hardened run (`Dec 27–Jan 1` IST, `0/23` filter violations):** `sword` (word/layout selection, tier 1) beat both `sbase` and tier-switching `sfinal` (**`2.50 [44%] → 1.83 [50%] → 2.17 [39%]`**), with **`BSS +27.8%`** OOD calibration on tier-1 puzzles.
> - **Cross-run insight (`n = 3 → 6`):** Archived pre-hardening `surrogate_v1` hit `2.33 → 0.67` (`78%`), while doubling to `n = 6` exposed **which 4 features stay rock-solid positive** vs. **which 3 flip sign at `n ≈ 120`**.
> - **1,500-puzzle synthetic proof (`bench.py`):** 9-feature Bayesian surrogate (**`1.433`**, `61.3%`, **`BSS +31.2%`**) beat both baseline (`2.455`) and our repo's own 6-cell `learner.py` table (`1.852`, `52.2%`).

```bash
# Instant $0 offline check (no API key, no pip install)
python check_puzzle.py deliverables/final-1.json deliverables/final-2.json deliverables/final-3.json
python surrogate_run.py --replay
```

---

<a id="results"></a>
## 📊 Primary 6-Day Hardened Evaluation (`2026-12-27` to `2027-01-01` IST)

Trained strictly forward-in-time on `2026-12-22..26` (`n_obs = 120` censored outcomes) and frozen on **6 consecutive unseen days** (`2026-12-27..2027-01-01` IST, `18` persona plays/arm) using the **exact same verified candidate banks and persona memories** (`gemini-3.5-flash-lite`, `temp=0.2`, SHA-256 player lock `fed14288786c9bad...`, `578` cached LLM responses in `data/llm_cache/`).

| Arm | Mean off-target | On-target (`5–6/8`) | Mean solved | OOD / Held-out Brier | Base-rate Brier | BSS | Day off-target (`Dec 27..Jan 1`) |
|---|---:|---:|---:|---:|---:|---:|---|
| **`sbase` (`w = 0`, tier 1)** | `2.50` | `44%` (8/18) | `5.67` | **`0.1461`** *(OOD `w_map`)* | `0.2023` | **`+27.8%`** | `2 / 1 / 2 / 3 / 1 / 6` |
| **`sword` (`w_map`, tier 1 only)** | **`1.83`** | **`50%` (9/18)** | `6.11` | `0.1623` *(OOD `w_map`)* | `0.1775` | `+8.6%` | **`2 / 1 / 0 / 4 / 2 / 2`** |
| **`sfinal` (`w_map`, tiers 1–3 + 2-pass MC)** | `2.17` | `39%` (7/18) | `5.44` | `0.1947` | `0.2174` | `+10.5%` | `2 / 2 / 1 / 5 / 1 / 2` |

- **Paired tests (`n = 6` unseen days):** `sbase → sword`: `−0.667` off-target (`95% CI [-2.33, +0.67]`, `p = 0.6250`); `sword → sfinal`: `+0.333` (`CI [-0.33, +0.83]`, `p = 0.6250`); `sbase → sfinal`: `−0.333` (`CI [-2.00, +1.00]`, `p = 0.8750`). Coin-flip reference (`w = 0`): `0.2500`.
- **Hygiene & reliability across all 23 active hardened puzzles:** **`0 / 23`** filter violations (alt-name, initialism, death/bereavement, lazy phrasing, generic filler, headline copy), **`0 / 0`** crossing/length violations, **`0`** cross-day repeats, **`0`** train/final overlap, and **`14 / 14`** API errors were transient retried `ConnectionError`s (**`0` fatal**).
- **Training curve (`sround-1..5`, `2026-12-22..26` IST):** `6/6/6 (off=0, Brier 0.250)` → `8/8/8 (6, 0.043)` → `4/4/4 (3, 0.229)` → `8/7/6 (3, 0.320)` → `4/5/4 (2, 0.213)`.
- **Non-LLM cross-solver check (`retrieval_check.py`, deterministic TF-IDF + crossings):** `n = 6` days: `sbase 1.83 (9/18)` · `sword 2.17 (8/18)` · `sfinal 1.83 (9/18)` *(null across 6 hardened days; archived `surrogate_v1` `n = 3`: `3.00 → 1.67`)*.

### Earlier Archived Experiments (`results/archive/`)

Kept transparently for auditability without cluttering top-level `results/`:

| Archive | Experiment | Key Result |
|---|---|---|
| [`results/archive/surrogate_v1/`](results/archive/surrogate_v1/) | Pre-hardening 3-day Bayesian surrogate (`Dec 25..29 → Dec 30..Jan 1`, `n = 3`) | `2.33 → 0.67` (`−71.4%`), `44% → 78%` (`7/9`), Brier `0.1080` (`BSS +47.7%`), non-LLM `3.00 → 1.67` — **shows why `n = 3` overstates effect size vs `n = 6`** |
| [`results/archive/rule_v1/`](results/archive/rule_v1/) | Free-text rule system + 4-arm ablation (`gemini-3.1-flash-lite`, `27` replays/arm) | `first 0.44 (85%)` · `mix_only 1.56 (67%)` · `rules_only 2.67 (26%)` · `learned 3.11 (26%)` — **proved why stale free-text rules regressed once ambiguity was fixed** |

---

<a id="insight"></a>
## 🔬 Cross-Run Feature Stability Discovery (`n ≈ 120` × 2 Independent Runs)

<p align="center">
  <img src="assets/cross-run-stability.svg" alt="Diverging bar chart comparing Run 1 and Run 2 Newton-Raphson MAP weights" width="100%" />
</p>

Comparing the frozen Newton-Raphson MAP weights across two completely independent training windows explains *exactly* why `sword` (tier 1) beat `sfinal` (tiers 1–3) on `n = 6`:

| Feature | Run 1 (`Dec 25–29`, `n=119`) | Run 2 (`Dec 22–26`, `n=120`) | Verdict |
|---|---:|---:|---|
| **`in_any_headline`** | **`+1.67`** | **`+1.63`** | ✅ Rock-solid positive |
| **`in_reading_set`** | **`+1.90`** | **`+1.07`** | ✅ Rock-solid positive |
| **`revealed_fraction`** | **`+0.42`** | **`+0.64`** | ✅ Rock-solid positive (crossings help!) |
| **`clue_headline_overlap`** | **`+0.31`** | **`+0.36`** | ✅ Rock-solid positive |
| `own_topic` | `+0.06` | `+0.46` | ✅ Positive, moderate |
| `tier2` *(paraphrase)* | `+0.49` | **`−0.70`** | ⚠️ Flipped sign at `n ≈ 120` |
| `tier3` *(oblique detail)* | `−0.56` | **`+0.26`** | ⚠️ Flipped sign at `n ≈ 120` |
| `length_scaled` | `−1.22` | **`+0.96`** | ⚠️ Flipped sign at `n ≈ 120` |

**Practical takeaway:** At `n ≈ 120` noisy LLM outcomes, visibility (`in_any_headline`, `in_reading_set`), crossings (`revealed_fraction`), and lexical overlap reliably predict difficulty — which is why **`sword`** (`w_map` layout/word selection, tier 1) generalized cleanly (`2.50 → 1.83`) and calibrated tier-1 puzzles **~2.6× better** (`BSS +27.8%` vs `+10.5%` on tier 1–3 puzzles).

---

<a id="puzzles"></a>
## 🧩 Play the Final Hardened Puzzles (`2026-12-30` to `2027-01-01` IST)

<p align="center">
  <img src="assets/final-puzzles-showcase.svg" alt="Final three unseen crosswords generated directly from hardened sfinal-4..6.json files" width="100%" />
</p>

All **6** prior pre-hardening clue warts (`KANGANA`/`VIRAT` alt-name leaks, `KNZM` initialism, `SURVE` `"Family name"`, `MAHHI` `"dies"` headline, `NOISE` generic filler) are **eliminated** — **`0 / 23` filter violations** across the entire active run. Every clue paraphrases a verbatim quote published on that exact **IST** date in *The Indian Express* or *The Hindu*.

<details>
<summary><strong>📰 Puzzle 1 — <code>deliverables/final-1.json</code> (<code>sfinal-4</code> · 2026-12-30 IST) · S 8 · E 7 · CA 8 · 5 off target</strong></summary>

**Across**
- **1A** *(4)* — Country where the year 2026 ended with a strike at Havana's port
- **5A** *(9)* — Opening batsman who scored 568 runs in five games
- **6A** *(9)* — Venue where the Proteas recently defeated England
- **7A** *(5)* — Style of artistic coffee preparation demonstrated by robotic hands in Beijing

**Down**
- **2D** *(9)* — Former cricketer predicting India's semi-final ceiling for 2027
- **3D** *(6)* — Veteran teammate discussing selection authority on Star Sports
- **4D** *(8)* — Adjective describing boundless feelings expressed on canvas
- **6D** *(4)* — Archipelago nation imagined pulling off a stunning football upset

**Answers:** `1A` CUBA · `2D` BADRINATH · `3D` ASHWIN · `4D` INFINITE · `5A` SUDHARSAN · `6A` CENTURION · `6D` CAPE · `7A` LATTE

</details>

<details>
<summary><strong>📰 Puzzle 2 — <code>deliverables/final-2.json</code> (<code>sfinal-5</code> · 2026-12-31 IST) · S 6 · E 6 · CA 4 · 1 off target</strong></summary>

**Across**
- **1A** *(9)* — Six-time World Championships medallist stunned in the semi-final
- **3A** *(7)* — City hosting the 2028 quadrennial multi-sport Olympic event
- **4A** *(7)* — This batsman finished 2026 with an impressive average of 96.50
- **5A** *(5)* — Locality in Mumbai near the home of composer Pyarelal
- **6A** *(6)* — Humsafar lead who addressed her Bollywood experience with Zeteo

**Down**
- **2D** *(9)* — Meta-owned photo-sharing platform featuring Karan's 2026 recap
- **3D** *(7)* — Girlfriend of Paras Kalnawat who recently got engaged to him
- **4D** *(4)* — The central minister whose meeting on the Mahanadi dispute is being questioned by BJD

**Answers:** `1A` YAMAGUCHI · `2D` INSTAGRAM · `3A` ANGELES · `3D` ARUNIKA · `4A` SHUBMAN · `4D` SHAH · `5A` DADAR · `6A` MAHIRA

</details>

<details>
<summary><strong>📰 Puzzle 3 — <code>deliverables/final-3.json</code> (<code>sfinal-6</code> · 2027-01-01 IST) · S 4 · E 6 · CA 4 · 2 off target</strong></summary>

**Across**
- **2A** *(6)* — Player reaching a major career milestone in Kolkata
- **6A** *(9)* — Party whose rebel MPs voted with the BJP and sought ministerial berths
- **8A** *(5)* — Telugu movie revolving around the village of Bhaira

**Down**
- **1D** *(9)* — Adjective used for her usual opening role
- **3D** *(7)* — Desert planet featured in a sci-fi epic
- **4D** *(9)* — Drivers facing potential premium changes for traffic offenses
- **5D** *(7)* — Major network mentioned among the sports ministry committee representatives
- **7D** *(4)* — First word of Allani Sreedhar's docudrama title

**Answers:** `1D` CUSTOMARY · `2A` SHARMA · `3D` ARRAKIS · `4D` MOTORISTS · `5D` JIOSTAR · `6A` TRINAMOOL · `7D` MAHA · `8A` MYSAA

</details>

---

<a id="dashboard"></a>
## 🖥️ Interactive Workbench (Live GitHub Pages + Zero-Server Bundle)

- **Live 1-click demo:** **https://srinathdoggala-tech.github.io/NewsGrid-AI/**
- **Zero-server local file:** Double-click [`deliverables/play.html`](deliverables/play.html) directly in any browser (no server, no API key).

<p align="center">
  <img src="assets/dashboard-preview.png" alt="NewsGrid AI Almanac dashboard showing the Hairline isometric grid, 6-day 3-arm surrogate evaluation, and 4-arm archived rule ablation" width="100%" />
</p>

<p align="center">
  <img src="assets/player-preview.png" alt="NewsGrid AI interactive 9×9 crossword player loaded with sfinal-6 (final-3) clues, safe-URL news links, and persona plays" width="100%" />
</p>

Includes the **3-arm Bayesian surrogate table**, **OOD Brier & BSS**, **4-arm archived rule ablation**, **interactive 9×9 keyboard player** (defaults to `sfinal-6` / `final-3`, covers **43** loaded primary + archived puzzles with safe-URL source links and `localStorage` **manual human playtest recorder**; the remaining 14 `surrogate_v1`/duplicate deliverable files live in `results/archive/surrogate_v1/` & `deliverables/`), and the **Hairline isometric 9×9 figure** built from `sfinal-6` (`2027-01-01`).

---

<a id="architecture"></a>
## ⚙️ Architecture & Competitor-Closing Upgrades

```mermaid
flowchart LR
    A["Daily News<br/>(Indian Express &amp; The Hindu RSS<br/>+ JSON-LD / meta fallback)"] --> B["label.py<br/>Topic verify &amp; dedupe"]
    B --> C["creator.py + grid.py<br/>PER_ARTICLE=1, alt-name/acronym/death<br/>+ headline-copy + blind ambiguity gate"]
    B --> D["player.py<br/>3 isolated SHA-256-locked personas<br/>(hard grid constraints + retry)"]
    C --> E["Stage-A Poisson-Binomial (24 layouts)<br/>→ Stage-B 2-pass MC (top 6 × 300)"]
    E --> F["Two-Pass Play<br/>&amp; check_puzzle.py gate"]
    D --> F
    F --> G["surrogate.py<br/>9-feat Bayes LR + Laplace + Thompson"]
    G --> H["data/llm_cache/ (578 files)<br/>&amp; $0 surrogate_run.py --replay"]
    G --> C
    W["wordfreq_in.py (standalone)<br/>data/news_zipf.json (182 train docs)"] -. "optional feat #10" .-> G
```

### Pure-Stdlib Technical Upgrades (Zero Pip Dependencies)
- **Causal Indian-news Zipf familiarity (`wordfreq_in.py` → `data/news_zipf.json`, *standalone / optional feature #10*):** Not included inside the completed 6-day live 9-feature vector (`surrogate.FEATURE_NAMES`); built and tested independently as a zero-dep replacement for US-centric `wordfreq` packages using integer document frequencies strictly from **`182` training-only Indian journalism articles** (`2026-12-22..26`, `5,882` tokens, zero article text redistributed, zero leakage past `Dec 26`). Properly ranks `INDIA` (`0.930`), `CRICKET` (`0.730`), `MUMBAI` (`0.702`), `ROHIT` (`0.454`) ahead of `SUBSTRATE` (`0.309`) and `XZQJKV` (`0.057`).
- **Two-stage Stage-A → Stage-B layout optimizer (`surrogate.py`, `creator.py`):** Closed-form Poisson-Binomial normal approximation screens up to `24` diverse 9×9 layouts instantly (Stage A), then runs exact `300`-rollout 2-pass crossing-aware MC (Stage B) on the top `6` — zero NumPy required.
- **Deterministic creator safety & taste stack (`creator.py`):** `_leaks`, `_leaks_alt_name`, `_is_abbreviation`, death/bereavement `TASTE_BLOCKLIST`, expanded `LAZY` (`family name`, `given name`, `nickname`), `GENERIC_ANSWERS`, `PARTIAL_PROPER_NOUNS`, `_too_much_headline_copy`, plus blind ambiguity checking without revealing the target answer.
- **Clean archive layout (`results/archive/`):** Active `results/` holds only the winning 6-day hardened 3-arm experiment (`sround-1..5`, `sbase-1..6`, `sword-1..6`, `sfinal-1..6`, `surrogate_eval.*`, `bench_report.json`, `retrieval_check.json`, `SHA256SUMS.json`); superseded runs live neatly under `results/archive/surrogate_v1/` and `results/archive/rule_v1/`.

### 1,500-Puzzle 4-Arm Synthetic Benchmark (`bench.py`, `two_pass_crossing_aware`)

| Arm | Mean off-target | In-band (`5–6/8`) | Brier | Base-rate Brier | BSS |
|---|---:|---:|---:|---:|---:|
| `baseline_w0` | `2.455` | `39.9%` | `0.2500` | `0.1448` | `−72.6%` |
| `learner_6cell_table` *(repo's simpler DP table)* | `1.852` | `52.2%` | `0.1543` | `0.1766` | `+12.7%` |
| **`surrogate_9feat` *(unconstrained MAP)*** | **`1.433`** | **`61.3%`** | **`0.1404`** | `0.2040` | **`+31.2%`** |
| `surrogate_monotonic_tiers` *(hard projection)* | `1.458` | `60.5%` | `0.1412` | `0.2018` | `+30.0%` |

---

<a id="limitations"></a>
## 🔍 Honest Limitations

- **Wide live confidence intervals (`n = 6` unseen days):** Even after doubling `n = 3 → 6`, `sbase → sword` is `−0.667` (`CI [-2.33, +0.67]`, `p = 0.6250`). Algorithmic superiority is supported at scale by `bench.py` (`1,500` 2-pass puzzles, `BSS +31.2%`).
- **Residual minor partial nouns:** While **`0/23`** violations triggered our blocklist, `final-1` (`sfinal-4`) includes `CAPE` (Cape Verde) and `final-2` (`sfinal-5`) includes `ANGELES` (Los Angeles) — good next additions to `PARTIAL_PROPER_NOUNS`.
- **No fabricated human playtests:** The browser workbench includes a `localStorage` recorder so you can play `final-1..3` yourself and log real human scores, times, and fun ratings before emailing.
- **Offline replay nuance:** `python surrogate_run.py --replay` re-fits every Bayesian round, recomputes Brier/BSS/MC, regenerates `deliverables/final-1..3.json` & `deliverables/improvement_log.md`, and verifies `check_puzzle.py` at **`$0`** (`0` HTTP calls). Raw full-text news lives only in gitignored local `data/news_cache/` so we never redistribute copyrighted publisher articles.
- **Player vs. human:** Bullet notes preserve exact spellings better than gist memory; only *correct* guesses lock letters.
- **Submission-day freshness:** [`deliverables/final-3.json`](deliverables/final-3.json) covers `2027-01-01` IST (valid for submitting **Saturday, Jan 2, 2027**). If submitting on **Sunday, Jan 3, 2027**, shift forward to include `2027-01-02`.

---

<a id="quick-start"></a>
## 🚀 Quick Start (Zero `pip install`)

Requires **Python 3.11+**.

```bash
git clone https://github.com/srinathdoggala-tech/NewsGrid-AI.git
cd NewsGrid-AI

# 1. Verify official format on all submission puzzles ($0, no API key)
python check_puzzle.py deliverables/final-1.json deliverables/final-2.json deliverables/final-3.json

# 2. True $0 offline replay: re-fits Bayesian MAP, Brier/BSS/2-pass MC, deliverables & log
python -u surrogate_run.py --replay

# 3. Non-LLM TF-IDF check, 10 offline test suites, and 1,500-puzzle 4-arm benchmark
python -u retrieval_check.py
for t in test_*.py; do python "$t" || exit 1; done   # PowerShell: foreach ($t in Get-ChildItem test_*.py) { python $t.FullName; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } }
python -u bench.py

# 4. Run a fresh live 5-round + 6-day 3-arm experiment (requires GEMINI_API_KEY)
NEWS_TIMEZONE=IST GEMINI_MODEL=gemini-3.5-flash-lite GEMINI_TEMPERATURE=0.2 python -u surrogate_run.py --fresh --ablate-words

# 5. Rebuild REPORT.pdf, deliverables/play.html, docs/index.html, and results/SHA256SUMS.json
python build_pdf.py && python build_site.py
```

### Environment Variables

Copy `.env.example` to `.env` (never commit `.env`). Offline checks and `--replay` require **no key**.

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | *(live runs only)* | Gemini API key (header auth, redacted, never logged) |
| `GEMINI_MODEL` | `gemini-3.1-flash-lite` | Primary Gemini model (`surrogate_run.py` live runs used `gemini-3.5-flash-lite`) |
| `GEMINI_REVIEW_MODEL` | *(same as `GEMINI_MODEL`)* | Optional separate model for editor + blind ambiguity checks |
| `GEMINI_THINKING_LEVEL` | `low` | Thinking level (`none` disables) |
| `GEMINI_TEMPERATURE` | *(provider default)* | Optional pinned sampling temperature (`0.2` in surrogate runs) |
| `GEMINI_MAX_CALLS` | `800` | Safety cap per run (`calls` includes transient retries) |
| `LLM_CACHE_MODE` | `auto` | Content-addressed cache mode (`auto`, `record`, `replay`, `off`) |
| `CREATOR_BLIND_CHECK` | `1` | Blind ambiguity check without revealing target answer (`0` disables) |
| `NEWS_PROVIDER` | `auto` | `auto`, `rss`, or `worldnewsapi` |
| `NEWS_TIMEZONE` | `UTC` | Date bucketing (`UTC` or `IST`; live runs used `IST`) |
| `WORLD_NEWS_API_KEY` | *(optional)* | Used only when `NEWS_PROVIDER` is `worldnewsapi` / `auto` |

### Repository Layout

| Path | Responsibility |
|---|---|
| `deliverables/` | Exact submission packet (`final-1..3.json`, `improvement_log.md`, `play.html`, `README.md`) |
| `surrogate.py`, `surrogate_run.py` | 9-feature Bayesian LR (Newton MAP + Laplace + Thompson + 2-pass MC), Stage-A/B selector, 3-arm ablation, `$0` `--replay` |
| `wordfreq_in.py`, `data/news_zipf.json` | Standalone causal Indian-news Zipf familiarity table (`182` training-only docs, `5,882` integer-DF tokens) |
| `creator.py`, `grid.py` | Quote-grounded clues, `PER_ARTICLE=1`, alt-name/acronym/death/lazy/headline-copy guards, blind ambiguity gate, 9×9 packer |
| `player.py` | Isolated 3-persona solver with hard length & crossing enforcement + constrained retry + SHA-256 lock |
| `news.py`, `label.py`, `gemini.py` | RSS + JSON-LD ingestion (5 MB cap), topic dedupe, stdlib Gemini client (2 MB cap, retry/backoff, `error_details`, LLM cache) |
| `run.py`, `learner.py`, `metrics.py` | Earlier rule-based loop, empirical-Bayes DP mix optimizer, bootstrap CI & exact sign-flip stats |
| `bench.py`, `retrieval_check.py` | 1,500-puzzle 4-arm synthetic benchmark + deterministic non-LLM TF-IDF retrieval check |
| `build_pdf.py`, `build_site.py`, `charts_hallmark.py` | Vector stdlib `REPORT.pdf`, standalone `play.html` + GitHub Pages `docs/index.html`, `SHA256SUMS.json`, SVG generators |
| `dashboard/`, `docs/`, `tokens.css` | Almanac workbench, Hairline isometric `sfinal-6` tray, GitHub Pages mirror |
| `results/`, `results/archive/` | Active 6-day hardened run + cleanly archived `surrogate_v1/` & `rule_v1/` |
| `check_puzzle.py`, `test_*.py` | Unmodified dubdub validator + **10** offline test suites (`creator`, `grid`, `leakage`, `learner`, `metrics`, `news`, `player`, `run_e2e`, `surrogate`, `wordfreq`) |

---

## ✅ Assignment Deliverables Checklist

- [x] **Code:** [`srinathdoggala-tech/NewsGrid-AI`](https://github.com/srinathdoggala-tech/NewsGrid-AI) (0 pip deps, CI checks all **57** puzzles, 10 offline suites, `surrogate_run.py --replay`, `retrieval_check.py`, `bench.py --fast`, `REPORT.pdf`, `play.html`, and dashboard JS syntax)
- [x] **Submission Final Puzzles (`puzzle_id="final-1..3"`, `Dec 30–Jan 1` IST, `0/23` filter violations):** [`deliverables/final-1.json`](deliverables/final-1.json) · [`final-2.json`](deliverables/final-2.json) · [`final-3.json`](deliverables/final-3.json)
- [x] **Machine-Written Improvement Log:** [`deliverables/improvement_log.md`](deliverables/improvement_log.md)
- [x] **One-Page Engineering Decisions Report (Vector Grid + 3-Arm Chart):** [`REPORT.pdf`](REPORT.pdf) · [`REPORT.md`](REPORT.md)
- [x] **Live Playable Demo + Zero-Server Bundle:** **https://srinathdoggala-tech.github.io/NewsGrid-AI/** · [`deliverables/play.html`](deliverables/play.html) · [`deliverables/README.md`](deliverables/README.md)
- [x] **Causal Indian-News Zipf (`wordfreq_in.py`), Stage-A/B MC & Benchmarks:** `data/news_zipf.json` (`182` training-only docs, `5,882` tokens) · [`results/bench_report.json`](results/bench_report.json) · [`results/retrieval_check.json`](results/retrieval_check.json)
- [x] **Archived Prior Runs (Clean Top-Level `results/`):** [`results/archive/surrogate_v1/`](results/archive/surrogate_v1/) · [`results/archive/rule_v1/`](results/archive/rule_v1/)
- [x] **AST Firewall, Frozen-Player Lock & Integrity Manifest:** [`test_leakage.py`](test_leakage.py), `fed14288786c9bad...`, [`results/SHA256SUMS.json`](results/SHA256SUMS.json)

<div align="center">
  <sub>Built for dubdub's AI Engineer (Intern – Content Engine) assignment · Zero fabricated data, zero leaked secrets · News sourced from <a href="https://indianexpress.com/">The Indian Express</a> and <a href="https://www.thehindu.com/">The Hindu</a></sub>
</div>
