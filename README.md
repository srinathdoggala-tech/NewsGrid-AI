<div align="center">

<img src="assets/hero-banner.svg" alt="NewsGrid AI — Self-Improving News Crossword Agent" width="100%" />

<p>
  <a href="https://github.com/srinathdoggala-tech/NewsGrid-AI/actions/workflows/ci.yml"><img src="https://github.com/srinathdoggala-tech/NewsGrid-AI/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" /></a>
  <img src="https://img.shields.io/badge/Dependencies-0%20(stdlib%20only)-10b981?style=flat-square" alt="Zero Dependencies" />
  <img src="https://img.shields.io/badge/check__puzzle.py-14%2F14%20PASS-22c55e?style=flat-square" alt="14/14 puzzles pass check_puzzle.py" />
  <img src="https://img.shields.io/badge/Constraint%20Violations-0%20%2F%200-fbbf24?style=flat-square" alt="0 crossing and 0 wrong-length violations" />
  <img src="https://img.shields.io/badge/Model-gemini--3.1--flash--lite-8b5cf6?style=flat-square" alt="Gemini 3.1 Flash-Lite" />
</p>

<p>
  <a href="#results"><strong>Results</strong></a> ·
  <a href="#puzzles"><strong>Play the Puzzles</strong></a> ·
  <a href="#dashboard"><strong>Dashboard</strong></a> ·
  <a href="#architecture"><strong>Architecture</strong></a> ·
  <a href="#learning"><strong>Proof of Learning</strong></a> ·
  <a href="#limitations"><strong>Limitations</strong></a> ·
  <a href="#quick-start"><strong>Quick Start</strong></a> ·
  <a href="REPORT.md"><strong>One-Page Report</strong></a>
</p>

</div>

---

**NewsGrid AI** is an autonomous, self-improving news crossword engine built for the **dubdub AI Engineer (Intern – Content Engine)** assignment. Every day it ingests real Indian English journalism, packs a connected **9×9 crossword of 8 words**, has **three isolated, hard-constraint reader personas** play it, and **updates its own strategy automatically** — with zero manual edits between rounds and zero third-party Python packages.

> **Audit note:** An earlier unconstrained run had 42 crossing-letter violations, 47 wrong-length guesses, a taste-filter leak, a repeated answer across final days, and placeholder SVGs. Those defects were fixed in code, and the 5-round learning loop + 3-day unseen evaluation were re-run on `gemini-3.1-flash-lite`. Every number, grid, clue, and SVG below comes directly from [`results/`](results/).

---

<a id="results"></a>
## 📊 Results at a Glance

Evaluated **strictly forward-in-time** on 3 unseen news days (`2026-12-28`, `2026-12-29`, `2026-12-30` — including the day before `2026-12-31`), comparing baseline `strategy-0` against learned `strategy-1` across **27 paired persona plays each** (3 days × 3 personas × 3 repeats) on a single model (`gemini-3.1-flash-lite`).

| Metric | Initial (`strategy-0`) | Learned (`strategy-1`) | Delta |
|---|---:|---:|---:|
| **Mean off-target words / puzzle** *(lower is better)* | `2.56` | **`2.00`** | **`−0.56` (−21.8%)** |
| **95% paired bootstrap CI / sign-flip p** *(n = 9 pairs)* | — | `[-1.33, +0.22]` | `p = 0.3438` *(directional)* |
| **On-target plays (`5–6` of `8` words)** | `44%` (12 / 27) | `44%` (12 / 27) | `0 pp` |
| **`sports_fan` / `entertainment_fan` / `current_affairs_fan` avg.** | `6.4 / 6.9 / 6.9` | `6.7 / 6.8 / 6.4` | `+0.3 / −0.1 / −0.5` |
| **First-play off-target (Dec 28 / 29 / 30)** | `1 / 3 / 4` | **`1 / 2 / 3`** | **2 wins, 1 tie** |
| **Crossing / wrong-length violations (all 14 puzzles)** | *(42 / 47 prior)* | **`0 / 0`** | **100% compliant** |
| **Taste flags / generic / partial nouns / final repeats** | *(flagged prior)* | **`0 / 0 / 0 / 0`** | **14 / 14 PASS** |

*Separate pre-round calibration metric (all 5 rounds ran on `v0` before `v1` was promoted after R5): Brier score fell overall from `0.250` in R1 to `0.142` in R5 (`−43.1%`, peaking back to `0.225` in R3).*

*Every final puzzle (`final-1..3`) achieved `leak_free_rate = 1.0`, `non_lazy_rate = 1.0`, `9–10` crossings, `7–8` distinct source stories, and `4/4` own-headline matches. All 14 saved puzzles (`round-1..5`, `practice-3..5`, `baseline-1..3`, `final-1..3`) verified `0` crossing, length, taste, generic, and partial-noun violations.*

---

<a id="puzzles"></a>
## 🧩 Play the Final Puzzles

<p align="center">
  <img src="assets/final-puzzles-showcase.svg" alt="Final three unseen crosswords generated directly from saved JSONs" width="100%" />
</p>

All clues paraphrase exact verbatim quotes from articles published on each puzzle's exact UTC date in *The Indian Express* and *The Hindu*, and every answer appears verbatim in its source quote. Zero answers repeat across `final-1..3`. Click any puzzle to play before peeking at the answers.

<details>
<summary><strong>📰 Puzzle 1 — <code>final-1.json</code> (2026-12-28) · Sports 6 · Entertainment 7 · Current Affairs 6 · 1 off target</strong></summary>

**Across**
- **3A** *(7)* — Indian state whose Chief Minister faces severe criticism regarding communal politics
- **5A** *(4)* — Australian opener targeted by a major PSL franchise bid
- **7A** *(5)* — Female half of the filmmaker duo directing the short film
- **8A** *(8)* — Actor who portrays a senior lawyer character in the espionage action thriller

**Down**
- **1D** *(9)* — BBL team currently the subject of a potential $200 million sale
- **2D** *(6)* — Gujarat port authority signing a major cargo terminal agreement with Essar
- **4D** *(7)* — Production banner known for films like Kantara and Salaar
- **6D** *(5)* — Premier Indian first-class tournament cited for systems success

**Answers:** `1D` RENEGADES · `2D` KANDLA · `3A` KERALAM · `4D` HOMBALE · `5A` HEAD · `6D` RANJI · `7A` SNEHA · `8A` SIDDIQUE

</details>

<details>
<summary><strong>📰 Puzzle 2 — <code>final-2.json</code> (2026-12-29) · Sports 6 · Entertainment 7 · Current Affairs 7 · 2 off target</strong></summary>

**Across**
- **6A** *(7)* — Compact purifier being reviewed for urban homes troubled by city pollution
- **7A** *(5)* — Chess legend participating in the upcoming Kolkata tournament
- **8A** *(9)* — Practice the government intends to prevent with stricter law proposals

**Down**
- **1D** *(6)* — Hindustani raga mentioned as being linked to the monsoon season
- **2D** *(8)* — Actor who starred in the film Eetha
- **3D** *(6)* — Batting posture adjustment that helped a Vidarbha player find stability
- **4D** *(8)* — Country represented by Divyanshi’s semifinal opponent in the squash tournament
- **5D** *(7)* — Raga used in a 90-minute concert by Shruthi Shankar Kumar

**Answers:** `1D` MALHAR · `2D` SHRADDHA · `3D` STANCE · `4D` MALAYSIA · `5D` KAMBOJI · `6A` AIRVANA · `7A` ANAND · `8A` IMITATION

</details>

<details>
<summary><strong>📰 Puzzle 3 — <code>final-3.json</code> (2026-12-30) · Sports 8 · Entertainment 7 · Current Affairs 5 · 3 off target</strong></summary>

**Across**
- **5A** *(9)* — Archana's son who bought a flat with social media earnings
- **7A** *(8)* — Uzbek player who claimed Gukesh is truly classy
- **8A** *(6)* — She took two wickets in the 15th over against South Africa

**Down**
- **1D** *(9)* — South African captain who scored a fluent 54
- **2D** *(5)* — Chat show host for the Koffee Awards
- **3D** *(6)* — Community whose political party seeks more seats in Uttar Pradesh
- **4D** *(4)* — Middle Eastern nation mentioned alongside Cuba in strike reports
- **6D** *(3)* — Surgical strike film directed by Aditya Dhar

**Answers:** `1D` WOLVAARDT · `2D` KARAN · `3D` NISHAD · `4D` IRAN · `5A` AYUSHMAAN · `6D` URI · `7A` SINDAROV · `8A` DEEPTI

</details>

---

<a id="dashboard"></a>
## 🖥️ Interactive Dashboard

[`dashboard/`](dashboard/) ships a zero-build web workbench (Hallmark Almanac palette in [`tokens.css`](tokens.css)) that reads live JSON straight from [`results/`](results/):

<p align="center">
  <img src="assets/dashboard-preview.png" alt="NewsGrid AI interactive Almanac dashboard showing the Hairline isometric grid, evaluation ledger, and five-round learning ledger" width="100%" />
</p>

- **Overview:** Unseen 3-day evaluation, five-round learning ledger, hyperparameter sensitivity table, and constraint/taste audit.
- **Charts & strategy:** Pre-round Brier chart, off-target bars, First vs. Learned dot plot, word-mix evolution, and active clue rules.
- **Learning log:** Full round-by-round trace loaded directly from [`results/learning_memory.json`](results/learning_memory.json).
- **Play puzzles:** Interactive 9×9 keyboard player (`Arrow` / `Space` / `Backspace` / `Tab`) for any saved puzzle with source links, `Check puzzle`, `Reveal`, `Download JSON`, `Print`, and persona `Misses / limit` counts.
- **Hairline isometric figure:** Interactive single-stroke 9×9 tray of `final-1` ([`dashboard/crossword-figure.js`](dashboard/crossword-figure.js)) built on local [`dashboard/hairline-kernel.js`](dashboard/hairline-kernel.js) — hover lifts a clue run, pressing a crossing toggles Across/Down, and **Play tour** cycles `3A` → `4D` → `6D` → rest.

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
    B --> C["creator.py + grid.py<br/>Quote-grounded clues,<br/>taste/leak/generic guards"]
    B --> D["player.py<br/>3 isolated personas<br/>(hard grid constraints + retry)"]
    C --> E["Two-Pass Play<br/>&amp; check_puzzle.py gate"]
    D --> E
    E --> F["learner.py<br/>Empirical Bayes mix DP<br/>+ ≤2 rule edits"]
    F --> G["Same-Day Practice<br/>Validation Gate"]
    G -- "Better (or tie + lower<br/>expected off-target)" --> H["Promote strategy vN+1"]
    G -- "Worse" --> I["Undo &amp; keep vN"]
    H --> C
    I --> C
```

### The Three Fixed Player Personas

The player **never changes**, has **no memory across puzzles**, **never sees answers**, and enforces exact slot length and revealed crossing letters (one constrained retry before deferring/blanking):

| Persona | Reads full articles on | Sees on all other topics | Miss limit | Target |
|---|---|---|---:|---:|
| `sports_fan` | Cricket, football, other sports | Headlines only | **3** in a row | **5–6 / 8** |
| `entertainment_fan` | Films, TV, music, celebrities | Headlines only | **4** in a row | **5–6 / 8** |
| `current_affairs_fan` | Politics, business, tech, world | Headlines only | **6** in a row | **5–6 / 8** |

### Why Hybrid Math + LLM Learning?

1. **Counting is done by math (`learner.py`):** Faded (`0.8`) hierarchical empirical Bayes solve rates (`LEAN = 3`, `Beta(1, 1)` prior) feed an exact DP over `(solved, streak)` states (supporting optional `crossing_bonus`) to pick the nearby 8-word mix (`2–4`/topic, `≤2` moves/round, `0..4`/kind).
2. **Language is edited by Gemini — policed by code:** At most 2 edits/round (`add`/`edit`/`remove`), each citing valid word IDs; code strips invalid/answer-leaking rules, separates `round` vs. `practice` outcomes in `result_details`, and passes real `wrong_guesses` / `blank_misses` counts.
3. **Validation gate:** Changes run on a fresh same-day practice puzzle and are kept only if off-target distance strictly improves (or ties with lower `expected_mix_cost`).

**Final learned rules (`strategy-after-round-5.json`, `v1`):**
- `v1-1`: *"For article-level clues, ensure the answer is a central entity or major outcome directly linked to the headline to prevent random guessing by non-specialist readers."*
- `v1-2`: *"For readers in their primary topic, article-level clues must include a specific supporting detail or secondary participant mentioned in the full text to increase difficulty for the expert reader."*

---

<a id="learning"></a>
## 📈 Proof of Learning

### 1. Strategy Evolution & Out-of-Sample Calibration (`2026-12-23` → `2026-12-27`)

<p align="center">
  <img src="assets/strategy-evolution.svg" alt="Strategy mix evolution and out-of-sample Brier score across 5 rounds" width="100%" />
</p>

Pre-round solve-rate **Brier score fell overall from `0.250` → `0.142` (`−43.1%`)** — non-monotonically, with a mid-run bump from `0.191` to `0.225` in Round 3 — while the practice gate held back over-corrections in Rounds 3 and 4 (`1 → 2` undone, `3 → 5` undone) before promoting `v1` in Round 5. Sensitivity analysis ([`results/sensitivity.json`](results/sensitivity.json)) across `fade ∈ {0.6, 0.8, 1.0}`, `lean ∈ {1, 3, 5}`, `move_penalty ∈ {0.0, 0.02, 0.1}`, and `crossing_bonus ∈ {0.0, 0.05, 0.10}` stayed stable at `2–4` headline words (expected cost `1.74–2.25`).

### 2. Baseline (`strategy-0`) vs. Learned (`strategy-1`) on Unseen Days

<p align="center">
  <img src="results/comparison.svg" alt="First creator vs learned creator on 3 unseen days" width="100%" />
</p>

### 3. Round-by-Round Learning Trace

| <img src="results/solved.svg" alt="Words solved per round" width="100%" /> | <img src="results/off_target.svg" alt="Words off target per round" width="100%" /> |
| :---: | :---: |

| Round | Date | Strategy | Scores (`S / E / CA`) | Off target | Pre-round Brier | Practice | Gate |
|---:|---|---|---|---:|---:|---:|---|
| 1 | `2026-12-23` | `v0` | `5 / 6 / 5` | `0` | `0.250` | — | On target |
| 2 | `2026-12-24` | `v0` | `6 / 6 / 6` | `0` | `0.191` | — | On target |
| 3 | `2026-12-25` | `v0` | `5 / 7 / 5` | `1` | `0.225` | `2` | Undone |
| 4 | `2026-12-26` | `v0` | `7 / 7 / 4` | `3` | `0.158` | `5` | Undone |
| 5 | `2026-12-27` | `v0 → v1` | `7 / 5 / 4` | `2` | `0.142` | `1` | **Kept** |

*Full log:* [`results/improvement_log.md`](results/improvement_log.md) · *Comparison:* [`results/comparison.md`](results/comparison.md) · *Metrics:* [`results/metrics.json`](results/metrics.json) · *Sensitivity:* [`results/sensitivity.json`](results/sensitivity.json)

---

<a id="limitations"></a>
## 🔍 Honest Limitations

- **Effect size is directional and cluster-correlated:** `n = 9` pairs are **3 replays of the same 3 puzzles**, not 9 independent days. Day-level means (`n = 3`): Dec 28 `1.00 → 0.67` (`−0.33`), Dec 29 `1.67 → 2.00` (`+0.33`, regression), Dec 30 `5.00 → 3.33` (`−1.67`, most of the gain). With hard constraints enabled, **0 / 42** persona plays gave up across all 14 puzzles (`6.4–6.9`/8 solved on finals).
- **Rule tension in the committed `v1` strategy:** `v1-1` (headline-linked central entity) and `v1-2` (supporting full-text detail) pull in slightly opposite directions while the creator writes one shared clue per word. `learner.py` `REFLECT` now explicitly forbids mutually conflicting rules on future runs.
- **Ablation study ready, quota-limited today:** `python -u run.py ablate 2026-12-28 2026-12-29 2026-12-30` isolates `first`, `mix_only`, `rules_only`, and `learned`, but `gemini-3.1-flash-lite` hit its daily free-tier quota after `learn` (`142` HTTP attempts) + `final` (`237` HTTP attempts, including `20` transient retries).
- **Committed puzzle quirks (left untouched in `results/`):** `SHRADDHA` repeated once between `round-2` and `final-2` (`run.py` now seeds `final()`/`ablate()` avoidance with `state["used_answers"]` for future runs); `final-2` has two ragas (`MALHAR`, `KAMBOJI`) and `5D` (`KAMBOJI`) went `0/3`; `final-1` `7A`/`8A` omit the interview subject / movie title; `final-3` draws `1D`/`8A` from the same cricket match report and `5A` (`AYUSHMAAN`) saw 2/3 single-letter misses (`AYUSHMANN`).
- **Same-day practice gate & model transparency:** Candidate edits are vetted on same-day practice puzzles rather than a separate held-out validation day. `gemini-3.6-flash` showed 503/timeouts, `gemini-3-flash-preview` capped at 20 RPD, and `gemini-3.5-flash-lite` exhausted daily quota during prior runs; all current results come strictly from `gemini-3.1-flash-lite`.
- **Player vs. human:** Bullet-note memory keeps exact spellings better than humans, 2-pass solving orders strictly by confidence rather than opportunistically jumping to newly constrained crossings, and only *correct* guesses lock crossing letters into the grid.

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
| `GEMINI_API_KEY` | *(required)* | Gemini API key (sent in header, never logged) |
| `GEMINI_MODEL` | `gemini-3.1-flash-lite` | Gemini model (matches committed `results/`) |
| `GEMINI_REVIEW_MODEL` | *(same as `GEMINI_MODEL`)* | Optional separate model for editor `REVIEW` pass |
| `GEMINI_THINKING_LEVEL` | `low` | Thinking level (`none` disables) |
| `GEMINI_TEMPERATURE` | *(provider default)* | Optional pinned temperature for tighter reproducibility |
| `GEMINI_MAX_CALLS` | `800` | Safety cap per run |
| `NEWS_PROVIDER` | `auto` | `auto`, `rss`, or `worldnewsapi` |
| `NEWS_TIMEZONE` | `UTC` | Date bucketing (`UTC` or `IST`) |
| `WORLD_NEWS_API_KEY` | *(optional)* | Used only when `NEWS_PROVIDER` is `worldnewsapi` / `auto` |

```bash
# Run all 5 autonomous learning rounds, 3 unseen final days, and 4-arm ablation
python -u run.py all

# Or individually:
python -u run.py learn
python -u run.py final 2026-12-28 2026-12-29 2026-12-30
python -u run.py ablate 2026-12-28 2026-12-29 2026-12-30

# Validate final puzzles & run all 6 offline unit test suites (no API key required)
python check_puzzle.py results/final-1.json results/final-2.json results/final-3.json

# Bash / macOS / Linux:
python test_creator.py && python test_grid.py && python test_learner.py && python test_metrics.py && python test_news.py && python test_player.py

# Windows PowerShell 5.1:
foreach ($t in "test_creator.py","test_grid.py","test_learner.py","test_metrics.py","test_news.py","test_player.py") { python $t; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } }
```

*(If submitting on Sunday, 3 Jan 2027, refresh with `python -u run.py final 2026-12-31 2027-01-01 2027-01-02` to include the day before submission.)*

### Repository Layout

| Path | Responsibility |
|---|---|
| `run.py` | Orchestrates `learn`, `final`, `ablate`, and `all` pipelines + writes logs/charts |
| `news.py` | *The Indian Express* / *The Hindu* RSS + JSON-LD extraction (and optional World News API) |
| `label.py` | Batched topic verification and article deduplication |
| `creator.py`, `grid.py` | Quote-grounded clue generation, taste/leak/generic guards, connected 9×9 grid packer |
| `player.py` | Isolated 3-persona solver with hard length & crossing-letter enforcement + constrained retry |
| `learner.py` | Empirical Bayes solve rates, `(solved, streak)` DP mix optimizer, ≤2 rule edits, sensitivity |
| `metrics.py` | Audit metrics, cross-day repeat detection, paired bootstrap CI & sign-flip test |
| `gemini.py` | Stdlib Gemini client with header auth, redaction, retry/backoff, and quota fail-fast |
| `charts.py`, `charts_hallmark.py` | Data-driven SVG chart and showcase generators (`results/*.svg`, `assets/*.svg`) |
| `check_puzzle.py` | dubdub's unmodified puzzle validator |
| `dashboard/`, `tokens.css` | Almanac interactive workbench, 9×9 player, and Hairline isometric figure |
| `test_*.py` | 6 offline unit test suites (`creator`, `grid`, `learner`, `metrics`, `news`, `player`) |

---

## ✅ Assignment Deliverables Checklist

- [x] **Code:** [`srinathdoggala-tech/NewsGrid-AI`](https://github.com/srinathdoggala-tech/NewsGrid-AI) (zero deps, CI checks `sample_puzzle.json`, `results/final-*.json`, and all 6 unit tests)
- [x] **3 Final Unseen Puzzles:** [`results/final-1.json`](results/final-1.json) · [`results/final-2.json`](results/final-2.json) · [`results/final-3.json`](results/final-3.json) (`PASS`, 0 violations, 0 repeats)
- [x] **Machine-Written Improvement Log:** [`results/improvement_log.md`](results/improvement_log.md) (+ [`results/learning_memory.json`](results/learning_memory.json))
- [x] **One-Page Engineering Decisions Report:** [`REPORT.md`](REPORT.md)
- [x] **Interactive Verification Workbench:** [`dashboard/`](dashboard/) (local HTTP server; live `results/` data + playable grids)

<div align="center">
  <sub>Built for dubdub's AI Engineer (Intern – Content Engine) assignment · Zero fabricated data, zero leaked secrets · News sourced from <a href="https://indianexpress.com/">The Indian Express</a> and <a href="https://www.thehindu.com/">The Hindu</a></sub>
</div>
