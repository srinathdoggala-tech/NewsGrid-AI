<div align="center">

<img src="assets/hero-banner.svg" alt="NewsGrid AI — Self-Improving News Crossword Agent" width="100%" />

<p>
  <a href="https://github.com/srinathdoggala-tech/NewsGrid-AI/actions/workflows/ci.yml"><img src="https://github.com/srinathdoggala-tech/NewsGrid-AI/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" /></a>
  <img src="https://img.shields.io/badge/Dependencies-0%20(stdlib%20only)-10b981?style=flat-square" alt="Zero Dependencies" />
  <img src="https://img.shields.io/badge/check__puzzle.py-48%2F48%20PASS-22c55e?style=flat-square" alt="48/48 puzzles pass check_puzzle.py" />
  <img src="https://img.shields.io/badge/Constraint%20Violations-0%20%2F%200-fbbf24?style=flat-square" alt="0 crossing and 0 wrong-length violations" />
  <img src="https://img.shields.io/badge/LLM%20Cache-486%20files-8b5cf6?style=flat-square" alt="486 cached LLM responses" />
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

> **Three headline findings — zero cherry-picking:**
> 1. **Primary winning system — Pure-stdlib 9-feature Bayesian surrogate + Thompson sampling + 2-pass MC + clue tiers (`surrogate_run.py`, `gemini-3.5-flash-lite`, `temp=0.2`, frozen player lock `fed14288786c9bad...`):** Across 3 unseen days (`2026-12-30` to `2027-01-01` IST), mean off-target dropped **`2.33 → 0.67` (`−71.4%`)**, on-target jumped **`44% → 78%` (`4/9 → 7/9`, `final-3 = 5/6/5`, `0` off target)**, mean solved centered **`6.22 → 5.67`**, and held-out Brier hit **`0.1080`** vs constant base-rate **`0.2066`** (**BSS `+47.7%`**, coin-flip `w=0`: `0.2500`; OOD on `sbase`: **`0.1231`**, BSS **`+28.8%`**). A **deterministic non-LLM TF-IDF retrieval player** (`retrieval_check.py`) agreed in direction (**`3.00 → 1.67`**, `3/9 → 5/9`).
> 2. **Hardened 3-arm live ablation (`results/hardened_3arm/`, `Dec 22–29`, `0/14` filter violations):** After adding alt-name, acronym, death/bereavement, `family name`, and headline-copy guards, **`sword` (`w_map`, tier 1 only) beat both baseline and full tier-switching** (`1.67 [5/9] → 1.00 [7/9, 78%] → 1.67 [4/9]`), catching `tier2`/`tier3` sign instability at `n ≈ 120`! *(Days `Dec 30–Jan 1` paused at `gemini-3.5-flash-lite` daily 429 quota.)*
> 3. **1,500-puzzle 4-arm synthetic benchmark (`bench.py`, `two_pass_crossing_aware`):** `surrogate_9feat` (**`1.433`**, `61.3%`, Brier `0.1404`, BSS **`+31.2%`**) beat **both** baseline (`2.455`, `39.9%`) **and** the repo's own 6-cell `learner.py` table (`1.852`, `52.2%`, `0.1543`, BSS `+12.7%`). Every number, grid, clue, and SVG comes directly from [`deliverables/`](deliverables/) and [`results/`](results/).

---

<a id="results"></a>
## 📊 Results at a Glance (`2026-12-30` to `2027-01-01` IST)

### 1. Live Bayesian Surrogate + Clue Tiers (`surrogate_run.py` · `results/surrogate_eval.md`)

Evaluated **strictly forward-in-time** (`2026-12-25..29` train, `n_obs = 119` censored observations → `2026-12-30..2027-01-01` IST unseen paired finals) on the **exact same verified candidate banks and persona memories** (`gemini-3.5-flash-lite`, `temp=0.2`, SHA-256 locked player `fed14288786c9bad...`, `486` cached responses in `data/llm_cache/`). Exported cleanly with compliant `puzzle_id="final-1..3"` in [`deliverables/final-1.json`](deliverables/final-1.json)–[`final-3.json`](deliverables/final-3.json) plus machine-written [`deliverables/improvement_log.md`](deliverables/improvement_log.md).

| Arm | Mean off-target | On-target (`5–6/8`) | Mean solved | Held-out Brier (vs base-rate) | BSS | Day off-target (`Dec 30 / 31 / Jan 1`) |
|---|---:|---:|---:|---:|---:|---|
| **Baseline (`w = 0`, tier 1)** | `2.33` | `44%` (4/9) | `6.22` | `0.1231` OOD (base `0.1728`) | `+28.8%` | `5 / 1 / 1` |
| **Surrogate (`w_map`, tiers 1–3 + 2-pass MC)** | **`0.67`** | **`78%` (7/9)** | **`5.67`** | **`0.1080`** (base `0.2066`) | **`+47.7%`** | **`1 / 1 / 0` (`final-3 = 5/6/5`)** |

- **Non-LLM cross-solver check (`retrieval_check.py`, TF-IDF + length/crossings):** `3.00 → 1.67` off-target (`−1.33`), `3/9 → 5/9` on-target.
- **Word-sharing honesty (`sbase` vs `sfinal`):** `Dec 30: 2/8` shared (mixes word + tier selection, `5 → 1`); `Dec 31: 8/8` shared (pure tier tie, `1 → 1`); `Jan 1: 5/8` shared (`1 → 0`). Coin-flip reference (`w=0`): `0.2500`.
- **Training Brier (pre-play, out-of-sample):** `0.250 → 0.124 → 0.115 → 0.156 → 0.123` (`−50.8%` R1 → R5).
- **Learned `w_map` (pure stdlib Newton MAP):** `in_reading_set +1.90`, `in_any_headline +1.67`, `length_scaled −1.22`, `tier3 −0.56`, `tier2 +0.49`, `revealed_fraction +0.42`, `clue_headline_overlap +0.31`, `own_topic +0.06`, `bias −0.17`.
- **Honest stats:** `mean_diff = −1.67`, `CI [-4.00, 0.00]`, exact sign-flip `p = 0.5000` (`n = 3` distinct days: `2W/1T/0L`). Confirmed at scale by `bench.py` (`1,500` synthetic 2-pass puzzles: baseline `2.455 [39.9%]` → 6-cell `learner.py` `1.852 [52.2%]` → **9-feat surrogate `1.433 [61.3%]`, Brier `0.1404`, BSS `+31.2%`**; hard monotonic projection `1.458`).
- **Quality audit:** **`8/8`** unique stories per final puzzle, **`0`** cross-day repeats, **`0`** overlap with `sround-1..5`, **`48/48`** saved puzzles pass `check_puzzle.py` (incl. `deliverables/final-1..3.json` and 14 hardened 3-arm puzzles with **`0/14`** filter violations).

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

- **Minor clue quirks in `deliverables/final-1..3.json` (and why they are now fixed in code):** In the complete Dec 30–Jan 1 primary run (`sfinal-1..3`), `KANGANA`/`VIRAT` mention the surname (`Ranaut`/`Kohli`), `KNZM` is an initialism, `SURVE` uses `"Family name of..."`, `MAHHI` came from a `"dies"` headline, and `NOISE` is generic. All **6** patterns are now blocked deterministically in [`creator.py`](creator.py) (`_leaks_alt_name`, `_is_abbreviation`, death/bereavement `TASTE_BLOCKLIST`, expanded `LAZY`, `GENERIC_ANSWERS`, and `_too_much_headline_copy`), verified by unit tests and **`0/14` filter violations** across the new [`results/hardened_3arm/`](results/hardened_3arm/) run (`2026-12-22..29`; days `Dec 30–Jan 1` paused at `gemini-3.5-flash-lite` daily 429 quota).
- **Word vs. tier instability at small `n`:** Across two independent `gemini-3.5-flash-lite` training windows (`n ≈ 119–120`), `tier2`/`tier3` flipped sign (`+0.49/−0.56` → `−0.66/+0.31`). In `results/hardened_3arm/`, surrogate word/layout selection alone (`sword`, tier 1) hit **`1.00` off-target (`7/9 = 78%`)**, beating both `sbase` (`1.67`, `5/9`) and tier-switching `sfinal` (`1.67`, `4/9`).
- **Offline replay nuance:** `python surrogate_run.py --replay` re-derives every Bayesian fit, Brier/BSS metric, 2-pass MC check, `deliverables/final-1..3.json`, `deliverables/improvement_log.md`, and `check_puzzle.py` completely offline at `$0` (`0 HTTP calls`). Full live re-execution against raw prompts uses gitignored local `data/news_cache/` so we never redistribute copyrighted publisher articles in git.
- **Historical API telemetry & 2-pass MC:** The historical primary run logged `11` transient retried errors across `139` calls (prior to adding `gemini_usage.error_details`). On `sfinal-1..3`, 2-pass and 1-pass MC both predicted `59.0%` in-band vs `77.8%` observed (crossings rarely reordered clues).
- **Small live sample (`n = 3` unseen days):** On `surrogate_eval.json`, `2W/1T/0L` gives `p = 0.5000`; paired with `bench.py` (`1,500` synthetic 2-pass eval puzzles) and `retrieval_check.py` (non-LLM solver) for supporting evidence.
- **Player vs. human:** Bullet notes keep exact spellings better than human gist memory, confidence-ordered passes skip newly unlocked crossings mid-pass, and only *correct* guesses lock letters.
- **Submission-day note:** [`deliverables/final-3.json`](deliverables/final-3.json) covers `2027-01-01` IST (valid for submitting **Saturday, Jan 2, 2027**). If submitting on **Sunday, Jan 3, 2027**, shift forward to include `2027-01-02`.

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

# Run hardened Bayesian surrogate + 3-arm word-vs-tier ablation (5 train + 6 unseen days; caches news locally)
NEWS_TIMEZONE=IST GEMINI_MODEL=gemini-3.5-flash-lite GEMINI_TEMPERATURE=0.2 LLM_CACHE_MODE=auto python -u surrogate_run.py --fresh --ablate-words

# True $0 offline replay: re-fits Bayesian MAP round-by-round, recomputes Brier/BSS/2-pass MC,
# regenerates deliverables/final-1..3.json + deliverables/improvement_log.md, and validates check_puzzle.py
python -u surrogate_run.py --replay

# Non-LLM deterministic TF-IDF retrieval sanity check & 1,500-puzzle 4-arm benchmark
python -u retrieval_check.py
python -u bench.py

# Rebuild standalone deliverables/play.html, GitHub Pages docs/index.html, REPORT.pdf, and results/SHA256SUMS.json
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
| `surrogate.py`, `surrogate_run.py` | Pure-stdlib 9-feature Bayesian LR (Newton MAP + Laplace + Thompson + 2-pass MC), 3-arm ablation, `$0` `--replay`, deliverable export |
| `bench.py`, `retrieval_check.py` | 1,500-puzzle 4-arm benchmark (`baseline`, `6-cell learner`, `9-feat`, `monotonic`) + deterministic non-LLM TF-IDF retrieval check |
| `build_site.py`, `build_pdf.py` | Zero-server `deliverables/play.html`, GitHub Pages `docs/index.html`, `results/SHA256SUMS.json`, and vector-illustrated stdlib `REPORT.pdf` |

---

## ✅ Assignment Deliverables Checklist

- [x] **Code:** [`srinathdoggala-tech/NewsGrid-AI`](https://github.com/srinathdoggala-tech/NewsGrid-AI) (zero deps, CI validates all **48** puzzles, 9 offline suites, `surrogate_run.py --replay`, `retrieval_check.py`, `bench.py --fast`, `REPORT.pdf`, `play.html`, and dashboard JS syntax)
- [x] **Submission Final Puzzles (`puzzle_id="final-1..3"`, `2026-12-30` to `2027-01-01` IST):** [`deliverables/final-1.json`](deliverables/final-1.json) · [`deliverables/final-2.json`](deliverables/final-2.json) · [`deliverables/final-3.json`](deliverables/final-3.json) (`PASS`, **`2.33 → 0.67`**, **`44% → 78%`**, `Brier 0.1080` vs base-rate `0.2066`, **BSS `+47.7%`**) + [`results/surrogate_eval.md`](results/surrogate_eval.md)
- [x] **Machine-Written Improvement Log (Surrogate Run `sround-1..5`):** [`deliverables/improvement_log.md`](deliverables/improvement_log.md) *(earlier rule-system log preserved in [`results/improvement_log.md`](results/improvement_log.md))*
- [x] **Hardened 3-Arm Live Ablation (`0/14` filter violations):** [`results/hardened_3arm/`](results/hardened_3arm/) (`sbase 1.67` → **`sword 1.00 [78%]`** → `sfinal 1.67`; earlier 4-arm rule ablation in [`results/ablation.md`](results/ablation.md))
- [x] **1,500-Puzzle 4-Arm Synthetic Benchmark & Non-LLM Retrieval Check:** [`results/bench_report.json`](results/bench_report.json) (`2.455 → 1.852 [6-cell] → 1.433 [9-feat]`, BSS `+31.2%`) + [`results/retrieval_check.json`](results/retrieval_check.json) (`3.00 → 1.67`)
- [x] **Committed LLM Cache & True `$0` Offline Replay:** `data/llm_cache/` (`486` files) + `python surrogate_run.py --replay`
- [x] **One-Page Engineering Decisions Report:** [`REPORT.md`](REPORT.md) + vector-illustrated [`REPORT.pdf`](REPORT.pdf)
- [x] **Standalone Zero-Server Workbench & GitHub Pages Mirror:** [`deliverables/play.html`](deliverables/play.html) + [`docs/index.html`](docs/index.html) (includes localStorage manual human playtest recorder)
- [x] **AST Firewall, Frozen-Player Lock & Integrity Manifest:** [`test_leakage.py`](test_leakage.py), `fed14288786c9bad...`, [`results/SHA256SUMS.json`](results/SHA256SUMS.json)

<div align="center">
  <sub>Built for dubdub's AI Engineer (Intern – Content Engine) assignment · Zero fabricated data, zero leaked secrets · News sourced from <a href="https://indianexpress.com/">The Indian Express</a> and <a href="https://www.thehindu.com/">The Hindu</a></sub>
</div>
