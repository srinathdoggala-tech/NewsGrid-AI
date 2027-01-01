<div align="center">

<img src="assets/hero-banner.svg" alt="NewsGrid AI — Self-Improving News Crossword Agent" width="100%" />

<p>
  <a href="https://github.com/srinathdoggala-tech/NewsGrid-AI/actions/workflows/ci.yml"><img src="https://github.com/srinathdoggala-tech/NewsGrid-AI/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" /></a>
  <img src="https://img.shields.io/badge/Dependencies-0%20(stdlib%20only)-10b981?style=flat-square" alt="Zero Dependencies" />
  <img src="https://img.shields.io/badge/check__puzzle.py-31%2F31%20PASS-22c55e?style=flat-square" alt="31/31 puzzles pass check_puzzle.py" />
  <img src="https://img.shields.io/badge/Constraint%20Violations-0%20%2F%200-fbbf24?style=flat-square" alt="0 crossing and 0 wrong-length violations" />
  <img src="https://img.shields.io/badge/LLM%20Cache-224%20files%20(442%20KB)-8b5cf6?style=flat-square" alt="224 cached LLM responses for offline replay" />
</p>

<p>
  <a href="#results"><strong>Results</strong></a> ·
  <a href="#ablation"><strong>4-Arm Ablation</strong></a> ·
  <a href="#puzzles"><strong>Play the Puzzles</strong></a> ·
  <a href="#dashboard"><strong>Dashboard</strong></a> ·
  <a href="#architecture"><strong>Architecture</strong></a> ·
  <a href="#learning"><strong>Learning Trace</strong></a> ·
  <a href="#limitations"><strong>Limitations</strong></a> ·
  <a href="#quick-start"><strong>Quick Start</strong></a> ·
  <a href="REPORT.md"><strong>One-Page Report</strong></a>
</p>

</div>

---

**NewsGrid AI** is an autonomous, self-improving news crossword engine built for the **dubdub AI Engineer (Intern – Content Engine)** assignment. Every day it ingests real Indian English journalism, packs a connected **9×9 crossword of 8 words**, has **three isolated, hard-constraint reader personas** play it, and **updates its own strategy automatically** — with zero manual edits between rounds and zero third-party Python packages.

> **Two headline findings — zero cherry-picking:**
> 1. **Primary upgraded system — Pure-stdlib 9-feature Bayesian logistic regression + Thompson sampling + crossing-aware MC + clue tiers (`surrogate_run.py`, `gemini-3.5-flash-lite`, `temp=0.2`, frozen player lock `fed14288786c9bad...`, `224` cached LLM responses):** Across 3 unseen days (`2026-12-30` to `2027-01-01` IST), mean off-target dropped **`2.33 → 0.67` (`−71.4%`)**, on-target jumped **`44% → 78%` (`4/9 → 7/9`, `sfinal-3 = 5/6/5`, `0` off target)**, mean solved centered **`6.22 → 5.67`**, and held-out Brier fell **`0.2500 → 0.1080` (`−56.8%`)** — `2` wins, `1` tie, `0` losses.
> 2. **Earlier 4-arm ablation on free-text rules (`run.py`, `gemini-3.1-flash-lite`):** Exposing *why* we replaced free-text rules with Bayesian clue tiers — once `PER_ARTICLE = 1` and the blind ambiguity gate were enabled, stale free-text rules regressed `0.44 → 2.67` (`rules_only`), while `mix_only` was `1.56`. Every number, grid, clue, and SVG comes directly from [`results/`](results/).

---

<a id="results"></a>
## 📊 Results at a Glance (`2026-12-30` to `2027-01-01` IST)

### 1. Live Bayesian Surrogate + Clue Tiers (`surrogate_run.py` · `results/surrogate_eval.md`)

Evaluated **strictly forward-in-time** (`2026-12-25..29` train, `n_obs = 119` censored observations → `2026-12-30..2027-01-01` IST unseen paired finals) on the **exact same verified candidate banks and persona memories** (`gemini-3.5-flash-lite`, `temp=0.2`, SHA-256 locked player `fed14288786c9bad...`, `224` cached responses in `data/llm_cache/`).

| Arm | Mean off-target | On-target (`5–6/8`) | Mean solved | Held-out Brier | Day scores (`Dec 30 / Dec 31 / Jan 1`) |
|---|---:|---:|---:|---:|---|
| **Baseline (`w = 0`, tier 1)** | `2.33` | `44%` (4/9) | `6.22` | `0.2500` | `5 / 1 / 1` off target |
| **Surrogate (`w_map`, tiers 1–3 + MC)** | **`0.67`** | **`78%` (7/9)** | **`5.67`** | **`0.1080`** | **`1 / 1 / 0` off target (`sfinal-3 = 5/6/5`)** |

- **Training Brier (pre-play, out-of-sample):** `0.250 → 0.124 → 0.115 → 0.156 → 0.123` (`−50.8%` R1 → R5).
- **Learned `w_map` (pure stdlib Newton MAP):** `in_reading_set +1.90`, `in_any_headline +1.67`, `length_scaled −1.22`, `tier3 −0.56`, `tier2 +0.49`, `revealed_fraction +0.42`, `clue_headline_overlap +0.31`, `own_topic +0.06`, `bias −0.17`.
- **Honest stats:** `mean_diff = −1.67`, `CI [-4.00, 0.00]`, exact sign-flip `p = 0.5000` (`n = 3` distinct days: `2W/1T/0L`). Confirmed at scale by `bench.py` (`1,500` synthetic eval puzzles: `2.377 → 1.581`, `42.8% → 62.4%`, Brier **`−44.5%`**).
- **Quality audit (`sfinal-1..3`):** **`8/8`** unique stories per puzzle, **`0`** cross-day repeats, **`0`** overlap with `sround-1..5`, **`0/0/0/0/0`** violations across all **31/31** saved puzzles (`check_puzzle.py` PASS).

### 2. Earlier Free-Text Rule System (`run.py` · `gemini-3.1-flash-lite` · 27 replays/arm)

Evaluated strictly forward-in-time (`2026-12-23..27` → `2026-12-30..2027-01-01` IST), comparing baseline `strategy-0` against stale `strategy-1` across 27 paired persona plays per arm (`3` days × `3` personas × `3` repeats).

| Metric | Initial (`strategy-0`, `3H/5A`) | Stale Learned (`strategy-1`, `4H/4A`) | Delta |
|---|---:|---:|---:|
| **Mean off-target words / puzzle** *(lower is better)* | **`0.44`** | `3.11` | `+2.67` *(regression)* |
| **95% paired bootstrap CI / sign-flip p** *(n = 9 replay pairs)* | — | `[+2.00, +3.22]` | `p = 0.0039` |
| **Day-level mean off-target (`n = 3` distinct days)** | `0.33 / 0.00 / 1.00` | `2.33 / 2.33 / 4.67` | `+2.00 / +2.33 / +3.67` |
| **On-target plays (`5–6` of `8` words)** | **`85%` (23 / 27)** | `26%` (7 / 27) | `−59 pp` |
| **`sports_fan` / `entertainment_fan` / `current_affairs_fan` avg.** | `6.1 / 5.7 / 5.7` | `7.0 / 6.8 / 7.3` | `+0.9 / +1.1 / +1.6` |
| **All 31 saved puzzles (`check_puzzle.py` / violations)** | — | **`31 / 31 PASS`** | **`0 / 0 / 0 / 0 / 0`** |

---

<a id="ablation"></a>
## 🔬 Completed 4-Arm Causal Ablation (`results/ablation.md`)

Running all four arms on the exact same 3 unseen days (`2026-12-30`, `2026-12-31`, `2027-01-01` IST) isolated **why** `v1` regressed after we added `PER_ARTICLE = 1` and the blind ambiguity gate:

| Arm | Mix | Rules | Mean off-target | On-target rate | Mean solved |
|---|---|---|---:|---:|---:|
| **`first`** | `v0` (`3H/5A`) | none | **`0.44`** | **`85%` (23/27)** | `5.82` |
| **`mix_only`** | `v1` (`4H/4A`) | none | **`1.56`** | **`67%` (18/27)** | `6.22` |
| **`rules_only`** | `v0` (`3H/5A`) | `v1` (`v1-1`, `v1-2`) | **`2.67`** | **`26%` (7/27)** | `5.96` |
| **`learned`** | `v1` (`4H/4A`) | `v1` (`v1-1`, `v1-2`) | **`3.11`** | **`26%` (7/27)** | `7.04` |

**Causal takeaway:**
1. **Free-text rules (`v1-1` + `v1-2`) were the primary driver of the regression** (`0.44 → 2.67`, slashing on-target `85% → 26%` even at `3H/5A` — swinging wildly between `4/4/5` on Dec 30 and `7/7/7` on Dec 31).
2. **The mix shift (`3H/5A → 4H/4A`) added a smaller `+1.12` penalty** (`85% → 67%`), pushing `mix_only-1` to `8/8/8` while `mix_only-2` and `mix_only-3` hit `0` off-target!
3. **Why this happened:** `v1` was learned under an *earlier* creator (`PER_ARTICLE = 2`, no blind ambiguity check), where `v1-1` ("headline-linked central entity") compensated for ambiguous clues. Once code fixed ambiguity directly, stale `v1` overshot — a textbook lesson in **re-running the learning loop whenever the underlying creator policy changes**. *(In the earlier Dec 28–30 run without those guards, `v1` modestly beat `v0`: `2.56 → 2.00`, `p = 0.3438`, `44% → 44%`.)*

---

<a id="puzzles"></a>
## 🧩 Play the Final Surrogate Puzzles (`2026-12-30` to `2027-01-01` IST)

<p align="center">
  <img src="assets/final-puzzles-showcase.svg" alt="Final three unseen crosswords generated directly from saved sfinal-*.json files" width="100%" />
</p>

All clues paraphrase exact verbatim quotes from articles published on each puzzle's exact **IST** date in *The Indian Express* and *The Hindu*, and every answer appears verbatim in its source quote. **8/8 distinct source stories** per puzzle, **0** repeats across `sfinal-1..3`, and **0** overlap with `sround-1..5`. *(Earlier rule-system puzzles remain inspectable in [`results/final-1.json`](results/final-1.json)–[`final-3.json`](results/final-3.json) and in `deliverables/play.html`.)*

<details>
<summary><strong>📰 Puzzle 1 — <code>sfinal-1.json</code> (2026-12-30 IST) · Sports 7 · Entertainment 5 · Current Affairs 5 · 1 off target (vs 5)</strong></summary>

**Across**
- **4A** *(8)* — Uttarakhand Assembly Speaker appointed as the chairperson of the BJP campaign committee
- **7A** *(7)* — Ranaut who made the iconic nepotism remark
- **8A** *(5)* — Kohli whose spiritual side was recalled by the host

**Down**
- **1D** *(7)* — Trustee alongside Noel Tata and Neville Tata directed to submit meeting records
- **2D** *(8)* — Adjective used for the root and expressions in the display
- **3D** *(9)* — Tamil Nadu captain ruled out for the final two matches
- **5D** *(6)* — Artist behind 'When God First Made Animals'
- **6D** *(6)* — Cape Verdean footballer who shocked the defending champions

**Answers:** `1D` BHASKAR · `2D` INFINITE · `3D` SUDHARSAN · `4A` KHANDURI · `5D` MADHVI · `6D` CABRAL · `7A` KANGANA · `8A` VIRAT

</details>

<details>
<summary><strong>📰 Puzzle 2 — <code>sfinal-2.json</code> (2026-12-31 IST) · Sports 5 · Entertainment 7 · Current Affairs 6 · 1 off target (vs 1)</strong></summary>

**Across**
- **1A** *(6)* — Director Jake helming the movie Jumanji: Open World
- **4A** *(6)* — Former Indian cricketer who debated Pant's batting approach alongside Ashwin
- **6A** *(5)* — Former Australian captain urged by his coach not to end his Test career
- **7A** *(7)* — Walmart-backed dominant digital payments app granted an extension by NPCI

**Down**
- **1D** *(4)* — New Zealand Order of Merit honor bestowed upon Kane Williamson
- **2D** *(9)* — Noun featured in the K-Drama title 100 Days Of
- **3D** *(6)* — Assembly segment where Krishan Pal Malik won by 315 votes before becoming a minister
- **5D** *(5)* — Family name of the background musician who worked on 1,600 movies

**Answers:** `1A` KASDAN · `1D` KNZM · `2D` DECEPTION · `3D` BARAUT · `4A` CHOPRA · `5D` SURVE · `6A` SMITH · `7A` PHONEPE

</details>

<details>
<summary><strong>📰 Puzzle 3 — <code>sfinal-3.json</code> (2027-01-01 IST) · Sports 5 · Entertainment 6 · Current Affairs 5 · 0 off target (vs 1)</strong></summary>

**Across**
- **1A** *(9)* — Paper material used for printing specific denomination banknotes
- **3A** *(9)* — Rebel MPs from this party voted with BJP and pushed for a ministry
- **7A** *(5)* — What the batting coach said is always there about batters
- **8A** *(9)* — Festive date associated with Tribe's eye surgery

**Down**
- **2D** *(9)* — Festive timeframe hosting four specific film outings
- **4D** *(5)* — The Hitman playing his 300th ODI game
- **5D** *(5)* — Television performer formerly married to Jay Bhanushali
- **6D** *(5)* — Bodyguard whose social media comment drew public attention

**Answers:** `1A` SUBSTRATE · `2D` SANKRANTI · `3A` TRINAMOOL · `4D` ROHIT · `5D` MAHHI · `6D` SHERA · `7A` NOISE · `8A` CHRISTMAS

</details>

---

<a id="dashboard"></a>
## 🖥️ Interactive Dashboard & Standalone `play.html`

- **Zero-server standalone bundle:** Double-click [`deliverables/play.html`](deliverables/play.html) directly in any browser (no HTTP server, no API key — all **51** JSON datasets inlined!).
- **Local HTTP dashboard:** [`dashboard/`](dashboard/) reads live JSON straight from [`results/`](results/) (Hallmark Almanac palette in [`tokens.css`](tokens.css)).

<p align="center">
  <img src="assets/dashboard-preview.png" alt="NewsGrid AI interactive Almanac dashboard showing the Hairline isometric grid, Bayesian surrogate evaluation, 4-arm ablation, and learning ledger" width="100%" />
</p>

- **Overview:** Primary Bayesian surrogate evaluation (`2.33 → 0.67`, `44% → 78%`, `w_map`), 4-arm causal ablation table, earlier rule-system evaluation (with day-level breakdown), 5-round learning ledger, sensitivity table, and audit table (`31 / 31 PASS`).
- **Charts & strategy:** Pre-round Brier chart, off-target bars, First vs. Learned dot plot, word-mix evolution, and active clue rules.
- **Learning log:** Full round-by-round trace from [`results/learning_memory.json`](results/learning_memory.json).
- **Play puzzles:** Interactive 9×9 keyboard player (`Arrow` / `Space` / `Backspace` / `Tab`) defaulting to **`sfinal-3`** (`2027-01-01`, `5/6/5`, `0` off target) and covering all **31** saved puzzles (`sfinal`, `sbase`, `sround`, `final`, `baseline`, `mix_only`, `rules_only`, `round`, `practice`) with safe-URL source links, `Check puzzle`, `Reveal`, `Download JSON`, `Print`, and `Misses / limit`.
- **Hairline isometric figure:** Single-stroke 9×9 tray of `sfinal-3` (`2027-01-01`, [`dashboard/crossword-figure.js`](dashboard/crossword-figure.js)) built on local [`dashboard/hairline-kernel.js`](dashboard/hairline-kernel.js) — **Play tour** cycles `1A` → `4D` → `8A` → rest.

```bash
python -m http.server 8765 --bind 127.0.0.1
# Open http://127.0.0.1:8765/dashboard/
```

---

<a id="architecture"></a>
## ⚙️ How It Works

```mermaid
flowchart LR
    A["Daily News<br/>(Indian Express &amp; The Hindu RSS<br/>+ JSON-LD / meta fallback)"] --> B["label.py<br/>Topic verify &amp;<br/>deduplicate"]
    B --> C["creator.py + grid.py<br/>3 clue tiers, PER_ARTICLE=1,<br/>taste/leak + blind ambiguity gate"]
    B --> D["player.py<br/>3 isolated SHA-256-locked personas<br/>(hard grid constraints + retry)"]
    C --> E["Two-Pass Play<br/>&amp; check_puzzle.py gate"]
    D --> E
    E --> F["surrogate.py / learner.py<br/>9-feature Bayes LR + Thompson<br/>+ crossing-aware MC tier picker"]
    F --> G["data/llm_cache/<br/>Content-addressed replay cache"]
    F --> C
```

### The Three Fixed Player Personas

| Persona | Reads full articles on | Sees on all other topics | Miss limit | Target |
|---|---|---|---:|---:|
| `sports_fan` | Cricket, football, other sports | Headlines only | **3** in a row | **5–6 / 8** |
| `entertainment_fan` | Films, TV, music, celebrities | Headlines only | **4** in a row | **5–6 / 8** |
| `current_affairs_fan` | Politics, business, tech, world | Headlines only | **6** in a row | **5–6 / 8** |

### Why Hybrid Math + LLM Learning (Plus Blind Ambiguity Checking)?

1. **Counting is done by math (`learner.py`):** Faded (`0.8`) hierarchical empirical Bayes solve rates (`LEAN = 3`, `Beta(1, 1)` prior) feed an exact DP over `(solved, streak)` states to choose the nearby 8-word mix (`2–4`/topic, `≤2` moves/round, `0..4`/kind).
2. **Language is edited by Gemini — policed by code:** At most 2 edits/round citing valid word IDs; code strips invalid/answer-leaking rules, separates `round` vs `practice` scores, and `REFLECT` forbids mutually conflicting rules for the single shared clue.
3. **Blind ambiguity gate (`creator.py`):** Before packing, a blind check sees *only* `(clue, length, headline)` — **never the target answer** — and rejects clues where another same-length word cleanly fits.
4. **Cross-round disjointness (`run.py`):** `final()` and `ablate()` seed `avoid_answers` from `state["used_answers"]`, preventing training-round answers from repeating in unseen evaluations.
5. **Rolling default dates (`run.py`):** `default_days()` automatically chooses the 8 most recent completed days (5 learn + 3 final ending yesterday in `NEWS_TIMEZONE`) so future evaluators never hit pruned RSS windows.

---

<a id="learning"></a>
## 📈 Learning Trace (`2026-12-23` → `2026-12-27`)

<p align="center">
  <img src="assets/strategy-evolution.svg" alt="Strategy mix evolution and out-of-sample Brier score across 5 rounds" width="100%" />
</p>

<p align="center">
  <img src="results/comparison.svg" alt="First creator vs learned creator on 3 unseen days" width="100%" />
</p>

| <img src="results/solved.svg" alt="Words solved per round" width="100%" /> | <img src="results/off_target.svg" alt="Words off target per round" width="100%" /> |
| :---: | :---: |

| Round | Date | Strategy | Scores (`S / E / CA`) | Off target | Pre-round Brier | Practice | Gate |
|---:|---|---|---|---:|---:|---:|---|
| 1 | `2026-12-23` | `v0` | `5 / 6 / 5` | `0` | `0.250` | — | On target |
| 2 | `2026-12-24` | `v0` | `6 / 6 / 6` | `0` | `0.191` | — | On target |
| 3 | `2026-12-25` | `v0` | `5 / 7 / 5` | `1` | `0.225` | `2` | Undone |
| 4 | `2026-12-26` | `v0` | `7 / 7 / 4` | `3` | `0.158` | `5` | Undone |
| 5 | `2026-12-27` | `v0 → v1` | `7 / 5 / 4` | `2` | `0.142` | `1` | **Kept** |

*Files:* [`results/improvement_log.md`](results/improvement_log.md) · [`results/comparison.md`](results/comparison.md) · [`results/ablation.md`](results/ablation.md) · [`results/metrics.json`](results/metrics.json) · [`results/sensitivity.json`](results/sensitivity.json)

---

<a id="limitations"></a>
## 🔍 Honest Limitations

- **Minor clue quirks inspected openly:** In `sfinal-1`, `KANGANA`/`VIRAT` mention the surname (`Ranaut`/`Kohli`); in `sfinal-2`, `KNZM` is an abbreviation and `SURVE` uses `"Family name of..."` (slipped past `\bsurname\b`); in `sfinal-3`, `NOISE` is somewhat generic; in `final-2`, `TEENAGER`/`KAUN`.
- **Small live sample (`n = 3` unseen days):** On `surrogate_eval.json`, `2W/1T/0L` gives `p = 0.5000` (minimum two-sided sign-flip `p` at `n = 3` with one tie is `0.50`); paired with `bench.py` (`1,500` synthetic eval puzzles) for algorithmic convergence proof.
- **Note on `tier2` weight (`+0.49`):** On `n_obs = 119` attempts, `tier3` landed clearly negative (`−0.56`), while `tier2` skewed slightly positive (`+0.49`) — realistic small-sample variance.
- **Model separation:** `surrogate_run.py` ran cleanly on `gemini-3.5-flash-lite` (`temp=0.2`, `224` cached entries); the earlier `run.py` 4-arm ablation ran cleanly on `gemini-3.1-flash-lite` (no model mixing within any experiment).
- **Cluster-correlated sample & temperature:** `n = 9` pairs are 3 replays of 3 puzzles per arm (`n = 3` distinct days, all 3 trending the same way in `ablate`); `temperature` was left at provider default (`null`).
- **Same-day practice gate & RSS retention:** Candidate edits are vetted on same-day articles rather than a held-out day; old explicit dates may roll off RSS feeds after several days (default `run.py all` now uses rolling completed dates).
- **Player vs. human:** Bullet notes keep exact spellings better than human gist memory, confidence-ordered passes ignore newly unlocked crossings mid-pass, and only *correct* guesses lock letters.
- **Submission-day note:** `sfinal-3.json` covers `2027-01-01` IST (valid for submitting **Jan 2, 2027**). Before emailing, export copies with `"puzzle_id": "final-1..3"` to match the brief's exact table field. If submitting on **Sunday, Jan 3, 2027**, refresh forward to include `2027-01-02`.

---

<a id="quick-start"></a>
## 🚀 Quick Start

Requires **Python 3.11+** — **no `pip install` needed**.

```bash
git clone https://github.com/srinathdoggala-tech/NewsGrid-AI.git
cd NewsGrid-AI
cp .env.example .env      # PowerShell: Copy-Item .env.example .env
```

Set `GEMINI_API_KEY` in `.env` (or export it). News works out of the box via *The Indian Express* and *The Hindu* RSS feeds.

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | *(required)* | Gemini API key (header auth, redacted, never logged) |
| `GEMINI_MODEL` | `gemini-3.1-flash-lite` | Gemini model (matches committed `results/`) |
| `GEMINI_REVIEW_MODEL` | *(same as `GEMINI_MODEL`)* | Optional separate model for editor + blind ambiguity checks |
| `CREATOR_BLIND_CHECK` | `1` | Blind ambiguity check without revealing target answer (`0` disables) |
| `GEMINI_THINKING_LEVEL` | `low` | Thinking level (`none` disables) |
| `GEMINI_TEMPERATURE` | *(provider default)* | Optional pinned temperature |
| `GEMINI_MAX_CALLS` | `800` | Safety cap per run (`calls` includes transient retries) |
| `NEWS_PROVIDER` | `auto` | `auto`, `rss`, or `worldnewsapi` |
| `NEWS_TIMEZONE` | `UTC` | Date bucketing (`UTC` or `IST`) |
| `WORLD_NEWS_API_KEY` | *(optional)* | Used only when `NEWS_PROVIDER` is `worldnewsapi` / `auto` |

```bash
# Run rolling 5 learning rounds + 3 unseen final days + 4-arm ablation automatically
NEWS_TIMEZONE=IST python -u run.py all

# Validate final puzzles & run all 9 offline unit + e2e + leakage + surrogate suites (no API key needed)
python check_puzzle.py results/final-1.json results/final-2.json results/final-3.json

# Bash / macOS / Linux:
for t in test_*.py; do python "$t" || exit 1; done
python bench.py

# Windows PowerShell 5.1:
foreach ($t in "test_creator.py","test_grid.py","test_learner.py","test_metrics.py","test_news.py","test_player.py","test_run_e2e.py","test_leakage.py","test_surrogate.py") { python $t; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } }
python bench.py

# Run upgraded Bayesian surrogate + clue-tier + Thompson sampling loop (records LLM cache in data/llm_cache/)
NEWS_TIMEZONE=IST GEMINI_MODEL=gemini-3.5-flash-lite GEMINI_TEMPERATURE=0.2 LLM_CACHE_MODE=auto python -u surrogate_run.py
# Replay the committed 224-file run offline at $0 cost (exact model + temp required for cache key match):
NEWS_TIMEZONE=IST GEMINI_MODEL=gemini-3.5-flash-lite GEMINI_TEMPERATURE=0.2 LLM_CACHE_MODE=replay python -u surrogate_run.py

# Rebuild standalone deliverables/play.html, REPORT.pdf, and results/SHA256SUMS.json
python build_pdf.py && python build_site.py
```

### Repository Layout

| Path | Responsibility |
|---|---|
| `run.py` | Rolling-date `learn`, `final`, `ablate`, `all` orchestrator + checkpoints/reports |
| `news.py` | *The Indian Express* / *The Hindu* RSS + JSON-LD extraction (5 MB cap, optional World News API) |
| `label.py` | Batched topic verification and deduplication (module-level `gemini.ask`) |
| `creator.py`, `grid.py` | Quote-grounded clues, `PER_ARTICLE=1` (fallback `2`), taste/leak + blind ambiguity gate, 9×9 packer |
| `player.py` | Isolated 3-persona solver with hard length & crossing-letter enforcement + constrained retry |
| `learner.py` | Empirical Bayes solve rates, `(solved, streak)` DP mix optimizer, ≤2 consistent rule edits |
| `metrics.py` | Audit metrics, `day_level` cluster stats, cross-day repeats, bootstrap CI & sign-flip test |
| `gemini.py` | Stdlib Gemini client (header auth, redaction, 2 MB cap, retry/backoff, quota fail-fast) |
| `charts.py`, `charts_hallmark.py` | Data-driven SVG generators (`results/*.svg`, `assets/*.svg`) |
| `check_puzzle.py` | dubdub's unmodified puzzle validator |
| `dashboard/`, `tokens.css` | Almanac interactive workbench, 31-puzzle player (`safeUrl`), and Hairline figure |
| `test_*.py` | 9 offline suites (`creator`, `grid`, `learner`, `metrics`, `news`, `player`, `run_e2e`, `leakage`, `surrogate`) |
| `surrogate.py`, `surrogate_run.py` | Pure-stdlib 9-feature Bayesian logistic regression (Newton MAP + Laplace + Thompson + crossing MC) & clue-tier runner |
| `bench.py` | 100-reader × 5-seed synthetic convergence benchmark (`results/bench_report.json`) |
| `build_site.py`, `build_pdf.py` | Zero-server `deliverables/play.html` bundler, `results/SHA256SUMS.json`, and stdlib `REPORT.pdf` generator |

---

## ✅ Assignment Deliverables Checklist

- [x] **Code:** [`srinathdoggala-tech/NewsGrid-AI`](https://github.com/srinathdoggala-tech/NewsGrid-AI) (zero deps, CI validates all **31** puzzles, 9 offline suites, `bench.py --fast`, `REPORT.pdf`, `play.html`, and dashboard JS syntax)
- [x] **Bayesian Surrogate Live Final Puzzles (`2026-12-30` to `2027-01-01` IST):** [`results/sfinal-1.json`](results/sfinal-1.json) · [`results/sfinal-2.json`](results/sfinal-2.json) · [`results/sfinal-3.json`](results/sfinal-3.json) (`PASS`, **`2.33 → 0.67`**, **`44% → 78%`**, `Brier 0.2500 → 0.1080`, `8/8` unique stories, `0` repeats) + [`results/surrogate_eval.md`](results/surrogate_eval.md)
- [x] **Original Rule-System Finals & Completed 4-Arm Ablation:** [`results/final-1.json`](results/final-1.json)–[`final-3.json`](results/final-3.json) + [`results/ablation.md`](results/ablation.md) (`first 0.44` / `mix_only 1.56` / `rules_only 2.67` / `learned 3.11`)
- [x] **100-Reader × 5-Seed Synthetic Benchmark (`bench.py`):** [`results/bench_report.json`](results/bench_report.json) (`1,500` eval puzzles: `2.377 → 1.581`, `42.8% → 62.4%`, Brier `−44.5%`)
- [x] **Committed LLM Replay Cache:** `data/llm_cache/` (`224` files, `441.9 KB`, `LLM_CACHE_MODE=replay`)
- [x] **Machine-Written Improvement Log & Integrity Manifest:** [`results/improvement_log.md`](results/improvement_log.md) (+ [`results/learning_memory.json`](results/learning_memory.json) & [`results/SHA256SUMS.json`](results/SHA256SUMS.json))
- [x] **One-Page Engineering Decisions Report:** [`REPORT.md`](REPORT.md) + printable [`REPORT.pdf`](REPORT.pdf)
- [x] **Standalone Zero-Server Workbench:** [`deliverables/play.html`](deliverables/play.html) (and HTTP [`dashboard/`](dashboard/))
- [x] **AST Firewall & Frozen-Player SHA-256 Lock:** [`test_leakage.py`](test_leakage.py), `player.player_fingerprint()` (`fed14288786c9bad...`)

<div align="center">
  <sub>Built for dubdub's AI Engineer (Intern – Content Engine) assignment · Zero fabricated data, zero leaked secrets · News sourced from <a href="https://indianexpress.com/">The Indian Express</a> and <a href="https://www.thehindu.com/">The Hindu</a></sub>
</div>
