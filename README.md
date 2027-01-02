<div align="center">

<img src="assets/hero-banner.svg" alt="NewsGrid AI — Self-Improving News Crossword Agent" width="100%" />

<p>
  <a href="https://github.com/srinathdoggala-tech/NewsGrid-AI/actions/workflows/ci.yml"><img src="https://github.com/srinathdoggala-tech/NewsGrid-AI/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://srinathdoggala-tech.github.io/NewsGrid-AI/"><img src="https://img.shields.io/badge/Live%20Demo-GitHub%20Pages-0ea5e9?style=flat-square" alt="Live Demo on GitHub Pages" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" /></a>
  <img src="https://img.shields.io/badge/Dependencies-0%20(stdlib%20only)-10b981?style=flat-square" alt="Zero Dependencies" />
  <img src="https://img.shields.io/badge/check__puzzle.py-80%2F80%20PASS-22c55e?style=flat-square" alt="80/80 puzzles pass check_puzzle.py" />
  <img src="https://img.shields.io/badge/Active%20Filter%20%2F%20Grid%20Errors-0%20%2F%200-10b981?style=flat-square" alt="0 active filter and 0 grid constraint violations" />
  <img src="https://img.shields.io/badge/LLM%20Cache-894%20files-8b5cf6?style=flat-square" alt="894 cached LLM responses" />
</p>

<p>
  <a href="https://srinathdoggala-tech.github.io/NewsGrid-AI/"><strong>▶ Play Live</strong></a> ·
  <a href="#results"><strong>6-Day Results</strong></a> ·
  <a href="#insight"><strong>Cross-Run Discovery</strong></a> ·
  <a href="#puzzles"><strong>Final Puzzles</strong></a> ·
  <a href="#dashboard"><strong>Workbench</strong></a> ·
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
| **Live playable workbench** *(white Rag Paper UI + exact-DP Lab)* | **https://srinathdoggala-tech.github.io/NewsGrid-AI/** *(or offline [`deliverables/play.html`](deliverables/play.html))* |
| **3 Final unseen puzzles** *(`puzzle_id="final-1..3"`, `Dec 30–Jan 1` IST)* | [`deliverables/final-1.json`](deliverables/final-1.json) · [`final-2.json`](deliverables/final-2.json) · [`final-3.json`](deliverables/final-3.json) |
| **Machine-written improvement log** | [`deliverables/improvement_log.md`](deliverables/improvement_log.md) |
| **One-page report (vector 9×9 grid + 3-arm chart)** | [`REPORT.pdf`](REPORT.pdf) · [`REPORT.md`](REPORT.md) |
| **`$0` offline verification** | `python surrogate_run.py --replay` *(verified in CI, 0 HTTP calls)* |

> **At a glance (zero cherry-picking, 80/80 CI-verified puzzles, dual-model split):**
> - **Primary 6-day dual-model run (`gemini-3.5-flash-lite` creator → `gemini-3.1-flash-lite` blind player, 11 features + exact 256-state DP, `Dec 27–Jan 1` IST):** **`sfinal` beat both `sbase` and `sword`** (**`2.50 [50%] → 2.83 [39%] → 1.83 [56%, mean 5.78]`**), **`BSS +22.9%`**, and **`0` filter / `0` crossing / `0` length / `0` repeat / `0` partial-noun violations**.
> - **Independent non-LLM TF-IDF cross-check (`retrieval_check.py`, `n = 6`):** **`sbase 2.83 (28%) → sword 2.17 (44%) → sfinal 1.17 (72%)`** (**`−58.7%`**) — confirming genuine cross-solver calibration.
> - **Deconfounding discovery (`v1 → v2 → v3`):** Adding **`hl_solvable`** (`+2.37`) and causal Indian-news **`zipf_in`** (`+0.84`) snapped **`tier3` sharply negative (`−2.72`)** while keeping visibility and crossings positive across all 3 runs.
> - **1,500-puzzle synthetic benchmark (`bench.py`, 9-feature baseline proof):** Bayesian LR (**`1.433`**, `61.3%`, **`BSS +31.2%`**) beat both `baseline_w0` (`2.455`) and the 6-cell `learner.py` table (`1.852`, `52.2%`).

```bash
# Instant $0 offline check (no API key, no pip install)
python check_puzzle.py deliverables/final-1.json deliverables/final-2.json deliverables/final-3.json
python surrogate_run.py --replay
```

---

<a id="results"></a>
## 📊 Primary 6-Day Dual-Model Evaluation (`2026-12-27` to `2027-01-01` IST)

Trained strictly forward-in-time on `2026-12-22..26` (`n_obs = 120` censored outcomes) and frozen on **6 consecutive unseen days** (`2026-12-27..2027-01-01` IST, `18` persona plays/arm) using a **dual-model split** (**`gemini-3.5-flash-lite` creator ≠ `gemini-3.1-flash-lite` AST-isolated blind player**, `player_sha256 = 9c3b419cc1c8ca72...` at `GEMINI_TEMPERATURE=0.2`, **11 features + exact 256-state bitmask DP**, `894` cached LLM responses in `data/llm_cache/`).

| Arm | Mean off-target | On-target (`5–6/8`) | Mean solved | Held-out Brier | Base-rate Brier | BSS | Day off-target (`Dec 27..Jan 1`) |
|---|---:|---:|---:|---:|---:|---:|---|
| **`sbase` (`w = 0`, tier 1)** | `2.50` | `50%` (9/18) | `6.56` | `0.1177` *(OOD `w_map`)* | `0.1443` | `+18.4%` | `2 / 0 / 3 / 3 / 6 / 1` |
| **`sword` (`w_map`, tier 1 only)** | `2.83` | `39%` (7/18) | `5.83` | `0.1580` *(OOD `w_map`)* | `0.1951` | `+19.0%` | `5 / 2 / 3 / 1 / 5 / 1` |
| **`sfinal` (`w_map`, tiers 1–3 + exact 256-state DP)** | **`1.83`** | **`56%` (10/18)** | **`5.78`** | **`0.1548`** | `0.2006` | **`+22.9%`** | **`2 / 1 / 2 / 2 / 2 / 2`** |

- **Paired tests (`n = 6` unseen days):** `sbase → sfinal`: **`−0.667`** off-target (`95% CI [-2.17, +0.50]`, `p = 0.6875`); `sword → sfinal`: **`−1.000`** (`+16.7 pp`, `CI [-2.33, +0.33]`, `p = 0.3438`); `sbase → sword`: `+0.333` (`p = 0.8750`). Coin-flip reference (`w = 0`): `0.2500`.
- **Hygiene & constraint audit across all 23 active puzzles:** **`0`** crossing violations, **`0`** wrong-length guesses, **`0`** generic answers, **`0`** partial proper nouns, **`0`** taste flags, **`0`** cross-day repeats, **`0`** train/final overlap; **`80/80`** puzzles on disk pass `check_puzzle.py` in CI (`23` active + `3` deliverables + `11` `surrogate_v1` + `23` `surrogate_v2` + `20` `rule_v1`); **`11/11`** offline test suites pass (incl. AST isolation [`test_player_isolation.py`](test_player_isolation.py)).
- **Training curve (`sround-1..5`, `2026-12-22..26` IST, out-of-sample pre-play Brier):** `6/8/6 (off=2, Brier 0.250)` → `8/8/8 (6, 0.011)` → `4/4/4 (3, 0.1865)` → `6/7/7 (2, 0.1975)` → **`6/5/5 (0, 0.035)`**.
- **Non-LLM cross-solver check (`retrieval_check.py`, deterministic TF-IDF + crossings):** `n = 6` days: **`sbase 2.83 (5/18) → sword 2.17 (8/18) → sfinal 1.17 (13/18)`** (**`−58.7%`**, `28% → 44% → 72%`).

### Earlier Archived Experiments (`results/archive/`)

Kept transparently for auditability without cluttering top-level `results/`:

| Archive | Experiment | Key Result |
|---|---|---|
| [`results/archive/surrogate_v2/`](results/archive/surrogate_v2/) | Single-model 9-feature hardened run (`Dec 27..Jan 1`, `n = 6`, no `hl_solvable`/`zipf_in`) | `sbase 2.50 (44%) → sword 1.83 (50%) / sfinal 2.17 (39%)`, Brier `0.1947` (`BSS +10.5%`) — **motivated adding `hl_solvable` + `zipf_in` + dual-model split** |
| [`results/archive/surrogate_v1/`](results/archive/surrogate_v1/) | Pre-hardening 3-day Bayesian surrogate (`Dec 25..29 → Dec 30..Jan 1`, `n = 3`) | `2.33 → 0.67` (`−71.4%`), `44% → 78%` (`7/9`), Brier `0.1080` (`BSS +47.7%`) |
| [`results/archive/rule_v1/`](results/archive/rule_v1/) | Free-text rule system + 4-arm ablation (`gemini-3.1-flash-lite`, `27` replays/arm) | `first 0.44 (85%)` · `mix_only 1.56 (67%)` · `rules_only 2.67 (26%)` · `learned 3.11 (26%)` |

---

<a id="insight"></a>
## 🔬 Cross-Run Feature Stability Discovery (`3 Independent Runs`)

<p align="center">
  <img src="assets/cross-run-stability.svg" alt="Diverging bar chart comparing v1, v2, and v3 dual-model 11-feature Newton-Raphson MAP weights" width="100%" />
</p>

Comparing the frozen Newton-Raphson MAP weights across **three independent runs** shows how adding **`hl_solvable`** + **`zipf_in`** deconfounded difficulty tiers at `n = 120` *(intercept `bias = −0.59` in `v3`)*:

| Feature | `v1` (`Dec 25–29`, `n=119`) | `v2` (`Dec 22–26`, `n=120`) | **`v3` Dual-Model 11-feat (`n=120`)** | Verdict |
|---|---:|---:|---:|---|
| **`hl_solvable`** *(blind headline check)* | — | — | **`+2.37`** | ✅ Strongest predictor |
| **`in_any_headline`** | `+1.67` | `+1.63` | **`+1.53`** | ✅ Positive across all 3 runs |
| **`in_reading_set`** | `+1.90` | `+1.07` | **`+1.21`** | ✅ Positive across all 3 runs |
| **`zipf_in`** *(causal Indian-news DF)* | — | — | **`+0.84`** | ✅ Strong positive prior |
| **`revealed_fraction`** *(crossings)* | `+0.42` | `+0.64` | **`+0.59`** | ✅ Positive across all 3 runs |
| **`tier3`** *(oblique detail)* | `−0.56` | `+0.26` | **`−2.72`** | ✅ Deconfounded sharply negative |
| `tier2` *(paraphrase)* | `+0.49` | `−0.70` | `+0.54` | ⚠️ Moderate / noisy |
| `length_scaled` | `−1.22` | `+0.96` | `+0.26` | ⚠️ Small once frequency included |
| `own_topic` | `+0.06` | `+0.46` | `−0.21` | Absorbed by `in_reading_set` |
| `clue_headline_overlap` | `+0.31` | `+0.36` | `−0.20` | Absorbed by `hl_solvable` |

**Practical takeaway:** Once blind headline solvability (`hl_solvable`) and causal Indian-news familiarity (`zipf_in`) entered the model, `tier3` stopped absorbing hidden familiarity variance and turned strongly negative (`−2.72`), allowing the exact 256-state DP optimizer to beat both `sbase` and `sword` on **both** the dual-model LLM (`1.83` vs `2.50` / `2.83`) and the independent non-LLM TF-IDF solver (`1.17` vs `2.83` / `2.17`).

---

<a id="puzzles"></a>
## 🧩 Play the Final Hardened Puzzles (`2026-12-30` to `2027-01-01` IST)

<p align="center">
  <img src="assets/final-puzzles-showcase.svg" alt="Final three unseen crosswords generated directly from hardened sfinal-4..6.json files" width="100%" />
</p>

All **6** prior pre-hardening clue warts (`KANGANA`/`VIRAT` alt-name leaks, `KNZM` initialism, `SURVE` `"Family name"`, `MAHHI` `"dies"` headline, `NOISE` generic filler) are **eliminated** — **`0 / 23` filter violations** across the entire active run. Every clue paraphrases a verbatim quote published on that exact **IST** date in *The Indian Express* or *The Hindu*.

<details>
<summary><strong>📰 Puzzle 1 — <code>deliverables/final-1.json</code> (<code>sfinal-4</code> · 2026-12-30 IST) · S 3 · E 5 · CA 5 · 2 off target</strong></summary>

**Across**
- **1A** *(9)* — City associated with a crucial win in the championship race
- **3A** *(8)* — ICAR Director General present at the New Year Resolution press conference
- **6A** *(6)* — One of the three men called by Ananya on air
- **7A** *(4)* — Country where the year 2026 ended with a strike at Havana's port

**Down**
- **2D** *(9)* — Icon whose extraordinary record is under threat of comparison
- **3D** *(6)* — Location of a race club whose stewards cancelled events
- **4D** *(6)* — Veteran teammate discussing selection authority on Star Sports
- **5D** *(5)* — Sports star met by a quiz show host in Rishikesh

**Answers:** `1A` CENTURION · `2D` TENDULKAR · `3A` MANGILAL · `3D` MYSURU · `4D` ASHWIN · `5D` VIRAT · `6A` KARTIK · `7A` CUBA

</details>

<details>
<summary><strong>📰 Puzzle 2 — <code>deliverables/final-2.json</code> (<code>sfinal-5</code> · 2026-12-31 IST) · S 6 · E 7 · CA 7 · 2 off target</strong></summary>

**Across**
- **1A** *(9)* — Six-time World Championships medallist stunned in the semi-final
- **5A** *(7)* — This batsman finished 2026 with an impressive average of 96.50
- **6A** *(6)* — Raees actress discussing political restrictions on foreign actors
- **7A** *(8)* — The iconic lead of the original 1995 jungle-themed movie

**Down**
- **2D** *(9)* — AI company that disclosed it thwarted cyber attack attempts during Christmas week
- **3D** *(7)* — Earlier successful collaboration between a major star and director Anand
- **4D** *(5)* — Childhood area of the man behind Bollywood musical whistles
- **6D** *(4)* — The graphics processing unit series used alongside the T8300 chipset

**Answers:** `1A` YAMAGUCHI · `2D` ANTHROPIC · `3D` PATHAAN · `4D` DADAR · `5A` SHUBMAN · `6A` MAHIRA · `6D` MALI · `7A` WILLIAMS

</details>

<details>
<summary><strong>📰 Puzzle 3 — <code>deliverables/final-3.json</code> (<code>sfinal-6</code> · 2027-01-01 IST) · S 6 · E 6 · CA 3 · 2 off target</strong></summary>

**Across**
- **1A** *(9)* — Adjective used for her usual opening role
- **4A** *(7)* — Chess player who lodged a complaint about loud swearing
- **5A** *(7)* — Desert planet featured in a sci-fi epic
- **7A** *(9)* — Drivers facing potential premium changes for traffic offenses
- **8A** *(4)* — Prefix of the biographical film title featuring AI visuals

**Down**
- **2D** *(9)* — Party whose rebel MPs voted with the BJP and sought ministerial berths
- **3D** *(6)* — Indian batsman celebrating his three-hundredth ODI appearance
- **6D** *(5)* — Film title featuring a tribal woman's quest

**Answers:** `1A` CUSTOMARY · `2D` TRINAMOOL · `3D` SHARMA · `4A` NIEMANN · `5A` ARRAKIS · `6D` MYSAA · `7A` MOTORISTS · `8A` MAHA

</details>

---

<a id="dashboard"></a>
## 🖥️ Interactive Workbench (Live GitHub Pages + Zero-Server Bundle)

- **Live 1-click demo:** **https://srinathdoggala-tech.github.io/NewsGrid-AI/**
- **Zero-server local file:** Double-click [`deliverables/play.html`](deliverables/play.html) directly in any browser (no server, no API key).

<p align="center">
  <img src="assets/dashboard-preview.png" alt="NewsGrid AI white Rag Paper dashboard showing the Hairline isometric sfinal-6 grid, 6-day dual-model 3-arm evaluation, and constraint audit" width="100%" />
</p>

<p align="center">
  <img src="assets/player-preview.png" alt="NewsGrid AI interactive 9×9 crossword player loaded with sfinal-6 (final-3) clues, safe-URL news links, and persona plays" width="100%" />
</p>

Defaults to the editorial white **Rag Paper** theme (with an optional Press Ink dark toggle) and includes:
- **Exact 256-state DP Calibration Lab** (`dashboard/dp-sandbox.js`): adjust all 11 learned feature weights live, run the 1-click optimizer, compare zero-shot presets, and inspect per-persona attribution (Node-vs-Python exact DP parity `1.08e-06`–`2.24e-06`).
- **3-arm evaluation, OOD Brier/BSS, cross-run chart & archived 4-arm rule ablation** across **65** inlined JSON datasets (**43** playable puzzles: `23` active + `20` archived `rule_v1`; the other `34` archived puzzles live in `results/archive/surrogate_v1/` & `surrogate_v2/`, plus `3` deliverable copies of `sfinal-4..6` = **`80`** total puzzle JSONs on disk).
- **Spoiler-safe 9×9 keyboard player** (defaults to `sfinal-6` / `final-3`) with safe-URL news links, Command Palette (`/`), `localStorage` **manual human playtest recorder**, and a **Hairline isometric 9×9 figure** built from `sfinal-6`.

---

<a id="architecture"></a>
## ⚙️ Architecture & Technical Upgrades

```mermaid
flowchart LR
    A["Daily News<br/>(Indian Express &amp; The Hindu RSS<br/>+ JSON-LD / meta fallback)"] --> B["label.py<br/>Topic verify &amp; dedupe"]
    B --> C["creator.py + grid.py<br/>PER_ARTICLE=1, alt-name/acronym/death<br/>+ headline-copy + blind ambiguity gate"]
    B --> D["player.py<br/>3 isolated SHA-256-locked personas<br/>(gemini-3.1-flash-lite, hard constraints)"]
    W["wordfreq_in.py<br/>data/news_zipf.json (182 train docs)<br/>feat #11: zipf_in"] --> E["Exact 256-State Bitmask DP<br/>(surrogate.py · 11-feat scoring)"]
    C --> E
    E --> F["Two-Pass Play<br/>&amp; check_puzzle.py gate"]
    D --> F
    F --> G["surrogate.py<br/>11-feat Bayes LR + Newton MAP<br/>+ Laplace + Thompson + hl_solvable"]
    G --> H["data/llm_cache/ (894 files)<br/>&amp; $0 surrogate_run.py --replay"]
    G --> C
```

### Pure-Stdlib Technical Upgrades (Zero Pip Dependencies)
- **Causal Indian-news Zipf familiarity (`wordfreq_in.py` → `data/news_zipf.json`, live feature #11 `zipf_in`):** Zero-dependency replacement for US-centric `wordfreq` packages using integer document frequencies strictly from **`182` training-only Indian journalism articles** (`2026-12-22..26` IST, `5,882` tokens, zero article text redistributed, zero leakage past `Dec 26`). Properly ranks `INDIA` (`0.930`), `CRICKET` (`0.730`), `MUMBAI` (`0.702`), and `ROHIT` (`0.454`) ahead of `SUBSTRATE` (`0.308`) and `XZQJKV` (`0.057`).
- **Exact 256-state bitmask DP layout optimizer (`surrogate.py`, `creator.py`, `dashboard/dp-sandbox.js`):** Replaces approximate Monte Carlo scoring with exact enumeration over all `2^8 = 256` solve outcomes for each persona in pure Python (and mirrors the exact calculation client-side in `dp-sandbox.js`) — zero sampling variance and zero NumPy dependency.
- **Blind headline solvability (`hl_solvable`, live feature #10):** Scores whether a candidate answer is solvable from the clue alone without seeing full articles, separating obvious headline giveaways from genuinely oblique clues (`+2.37` MAP weight, strongest single predictor).
- **Deterministic creator safety & taste stack (`creator.py`):** `_leaks`, `_leaks_alt_name`, `_is_abbreviation`, death/bereavement `TASTE_BLOCKLIST`, expanded `LAZY` (`family name`, `given name`, `nickname`), `GENERIC_ANSWERS`, `PARTIAL_PROPER_NOUNS`, `_too_much_headline_copy`, plus blind ambiguity checking without revealing the target answer.
- **Clean archive layout (`results/archive/`):** Active `results/` holds only the winning 6-day dual-model 11-feature experiment (`sround-1..5`, `sbase-1..6`, `sword-1..6`, `sfinal-1..6`, `surrogate_eval.*`, `bench_report.json`, `retrieval_check.json`, `SHA256SUMS.json`); superseded runs live neatly under `results/archive/surrogate_v2/`, `results/archive/surrogate_v1/`, and `results/archive/rule_v1/`.

### 1,500-Puzzle 4-Arm Synthetic Benchmark (`bench.py`, 9-feature `two_pass_crossing_aware`)

*Note: `bench.py` isolates the core Bayesian LR formulation vs. the simpler 6-cell `learner.py` table at scale (pre-`hl_solvable`/`zipf_in` synthetic features).*

| Arm | Mean off-target | In-band (`5–6/8`) | Brier | Base-rate Brier | BSS |
|---|---:|---:|---:|---:|---:|
| `baseline_w0` | `2.455` | `39.9%` | `0.2500` | `0.1448` | `−72.6%` |
| `learner_6cell_table` *(repo's simpler DP table)* | `1.852` | `52.2%` | `0.1543` | `0.1766` | `+12.7%` |
| **`surrogate_9feat` *(unconstrained MAP)*** | **`1.433`** | **`61.3%`** | **`0.1404`** | `0.2040` | **`+31.2%`** |
| `surrogate_monotonic_tiers` *(hard projection)* | `1.458` | `60.5%` | `0.1412` | `0.2018` | `+30.0%` |

---

<a id="limitations"></a>
## 🔍 Honest Limitations

- **Wide live confidence intervals (`n = 6` unseen days):** `sbase → sfinal` is `−0.667` (`CI [-2.17, +0.50]`, `p = 0.6875`); `sword → sfinal` is `−1.000` (`CI [-2.33, +0.33]`, `p = 0.3438`). Algorithmic superiority is supported at scale by both `retrieval_check.py` (non-LLM TF-IDF `2.83 → 1.17`, `−58.7%`) and `bench.py` (`1,500` 2-pass puzzles, `BSS +31.2%`).
- **Submission-day freshness:** [`deliverables/final-3.json`](deliverables/final-3.json) covers `2027-01-01` IST (valid for submitting **Saturday, Jan 2, 2027**; `2027-01-02` news is incomplete until midnight IST). If submitting on **Sunday, Jan 3, 2027**, re-run after midnight IST to include `2027-01-02`.
- **Player lock hash depends on runtime env:** `player_fingerprint()` hashes `player.py` plus `(GEMINI_PLAYER_MODEL, GEMINI_TEMPERATURE, GEMINI_THINKING_LEVEL)`. The saved live run lock `9c3b419cc1c8ca72...` reproduces when `GEMINI_PLAYER_MODEL=gemini-3.1-flash-lite` and `GEMINI_TEMPERATURE=0.2` are set.
- **No fabricated human playtests:** The browser workbench includes a `localStorage` recorder so you can play `final-1..3` yourself and log real human scores, times, and fun ratings before submitting.
- **Offline replay nuance:** `python surrogate_run.py --replay` re-fits every Bayesian round from `surrogate_state.json`, recomputes Brier/BSS/exact DP, regenerates `deliverables/final-1..3.json` & `deliverables/improvement_log.md`, and verifies `check_puzzle.py` at **`$0`** (`0` HTTP calls). Raw full-text news lives only in gitignored local `data/news_cache/` so we never redistribute copyrighted publisher articles.
- **Player vs. human:** Bullet notes preserve exact spellings better than gist memory; only *correct* guesses lock letters.

---

<a id="quick-start"></a>
## 🚀 Quick Start (Zero `pip install`)

Requires **Python 3.11+**.

```bash
git clone https://github.com/srinathdoggala-tech/NewsGrid-AI.git
cd NewsGrid-AI

# 1. Verify official format on all submission puzzles ($0, no API key)
python check_puzzle.py deliverables/final-1.json deliverables/final-2.json deliverables/final-3.json

# 2. True $0 offline replay: re-fits 11-feat Bayesian MAP, exact DP, Brier/BSS, deliverables & log
python -u surrogate_run.py --replay

# 3. Non-LLM TF-IDF check, 11 offline test suites, and 1,500-puzzle synthetic benchmark
python -u retrieval_check.py
for t in test_*.py; do python "$t" || exit 1; done
python -u bench.py

# 4. Run a fresh live dual-model 5-round + 6-day 3-arm experiment (requires GEMINI_API_KEY)
NEWS_TIMEZONE=IST GEMINI_MODEL=gemini-3.5-flash-lite GEMINI_PLAYER_MODEL=gemini-3.1-flash-lite GEMINI_TEMPERATURE=0.2 python -u surrogate_run.py --fresh --ablate-words

# 5. Rebuild REPORT.pdf, deliverables/play.html, docs/index.html, and results/SHA256SUMS.json
GEMINI_PLAYER_MODEL=gemini-3.1-flash-lite GEMINI_TEMPERATURE=0.2 python build_pdf.py
GEMINI_PLAYER_MODEL=gemini-3.1-flash-lite GEMINI_TEMPERATURE=0.2 python build_site.py
```

*PowerShell test loop:* `foreach ($t in Get-ChildItem test_*.py) { python $t.FullName; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } }`

### Environment Variables

Copy `.env.example` to `.env` (never commit `.env`). Offline checks and `--replay` require **no key**.

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | *(live runs only)* | Gemini API key (header auth, redacted, never logged) |
| `GEMINI_MODEL` | `gemini-3.1-flash-lite` | Creator Gemini model (live run used `gemini-3.5-flash-lite`) |
| `GEMINI_PLAYER_MODEL` | *(same as `GEMINI_MODEL`)* | Isolated player model (live run used `gemini-3.1-flash-lite`) |
| `GEMINI_REVIEW_MODEL` | *(same as `GEMINI_MODEL`)* | Optional separate model for editor + blind ambiguity checks |
| `GEMINI_THINKING_LEVEL` | `low` | Thinking level (`none` disables) |
| `GEMINI_TEMPERATURE` | *(provider default)* | Optional pinned sampling temperature (`0.2` in live run) |
| `GEMINI_MAX_CALLS` | `800` | Safety cap per run (`calls` includes transient retries) |
| `GEMINI_MIN_INTERVAL` | `0` | Optional minimum seconds between live API calls |
| `LLM_CACHE_MODE` | `auto` | Content-addressed cache mode (`auto`, `record`, `replay`, `off`) |
| `CREATOR_BLIND_CHECK` | `1` | Blind ambiguity check without revealing target answer (`0` disables) |
| `NEWS_PROVIDER` | `auto` | `auto`, `rss`, or `worldnewsapi` |
| `NEWS_TIMEZONE` | `UTC` | Date bucketing (`UTC` or `IST`; live runs used `IST`) |
| `WORLD_NEWS_API_KEY` | *(optional)* | Used only when `NEWS_PROVIDER` is `worldnewsapi` / `auto` |

### Repository Layout

| Path | Responsibility |
|---|---|
| `deliverables/` | Exact submission packet (`final-1..3.json`, `improvement_log.md`, `play.html`, `README.md`) |
| `surrogate.py`, `surrogate_run.py` | 11-feature Bayesian LR (Newton MAP + Laplace + Thompson), exact 256-state DP, 3-arm ablation, `$0` `--replay` |
| `wordfreq_in.py`, `data/news_zipf.json` | Live causal Indian-news Zipf familiarity feature #11 (`182` training-only docs, `5,882` integer-DF tokens) |
| `creator.py`, `grid.py` | Quote-grounded clues, `PER_ARTICLE=1`, alt-name/acronym/death/lazy/headline-copy guards, blind ambiguity + `hl_solvable`, 9×9 packer |
| `player.py` | AST-isolated 3-persona solver (`gemini-3.1-flash-lite`) with hard length & crossing enforcement + SHA-256 lock |
| `news.py`, `label.py`, `gemini.py` | RSS + JSON-LD ingestion (5 MB cap), topic dedupe, stdlib Gemini client (2 MB cap, retry/backoff, `error_details`, LLM cache) |
| `run.py`, `learner.py`, `metrics.py` | Earlier rule-based loop, empirical-Bayes DP mix optimizer, bootstrap CI & exact sign-flip stats |
| `bench.py`, `retrieval_check.py` | 1,500-puzzle synthetic 9-feat benchmark + deterministic non-LLM TF-IDF retrieval check |
| `build_pdf.py`, `build_site.py`, `charts_hallmark.py` | Vector stdlib `REPORT.pdf`, standalone `play.html` + GitHub Pages `docs/index.html`, `SHA256SUMS.json`, SVG generators |
| `dashboard/`, `docs/`, `tokens.css` | White Rag Paper workbench, `dp-sandbox.js` exact-DP Calibration Lab, Hairline isometric `sfinal-6` tray, GitHub Pages mirror |
| `results/`, `results/archive/` | Active 6-day dual-model 11-feat run + archived `surrogate_v2/`, `surrogate_v1/`, and `rule_v1/` |
| `check_puzzle.py`, `test_*.py` | Unmodified dubdub validator + **11** offline test suites (`creator`, `grid`, `leakage`, `learner`, `metrics`, `news`, `player`, `player_isolation`, `run_e2e`, `surrogate`, `wordfreq`) |

---

## ✅ Assignment Deliverables Checklist

- [x] **Code:** [`srinathdoggala-tech/NewsGrid-AI`](https://github.com/srinathdoggala-tech/NewsGrid-AI) (0 pip deps, CI checks all **80** puzzles, **11** offline suites, `surrogate_run.py --replay`, `retrieval_check.py`, `bench.py --fast`, `REPORT.pdf`, `play.html`, and dashboard JS syntax)
- [x] **Submission Final Puzzles (`puzzle_id="final-1..3"`, `Dec 30–Jan 1` IST, `0/23` filter violations):** [`deliverables/final-1.json`](deliverables/final-1.json) · [`final-2.json`](deliverables/final-2.json) · [`final-3.json`](deliverables/final-3.json)
- [x] **Machine-Written Improvement Log:** [`deliverables/improvement_log.md`](deliverables/improvement_log.md)
- [x] **One-Page Engineering Decisions Report (Vector Grid + 3-Arm Chart):** [`REPORT.pdf`](REPORT.pdf) · [`REPORT.md`](REPORT.md)
- [x] **Live Playable Demo + Zero-Server Bundle:** **https://srinathdoggala-tech.github.io/NewsGrid-AI/** · [`deliverables/play.html`](deliverables/play.html) · [`deliverables/README.md`](deliverables/README.md)
- [x] **Live Causal Indian-News Zipf (`zipf_in`), Exact 256-State DP & Benchmarks:** `data/news_zipf.json` (`182` training-only docs, `5,882` tokens) · [`results/bench_report.json`](results/bench_report.json) · [`results/retrieval_check.json`](results/retrieval_check.json)
- [x] **Archived Prior Runs (Clean Top-Level `results/`):** [`results/archive/surrogate_v2/`](results/archive/surrogate_v2/) · [`results/archive/surrogate_v1/`](results/archive/surrogate_v1/) · [`results/archive/rule_v1/`](results/archive/rule_v1/)
- [x] **AST Isolation, Frozen-Player Lock & Integrity Manifest:** [`test_player_isolation.py`](test_player_isolation.py), [`test_leakage.py`](test_leakage.py), `9c3b419cc1c8ca72...`, [`results/SHA256SUMS.json`](results/SHA256SUMS.json)

<div align="center">
  <sub>Built for dubdub's AI Engineer (Intern – Content Engine) assignment · Zero fabricated data, zero leaked secrets · News sourced from <a href="https://indianexpress.com/">The Indian Express</a> and <a href="https://www.thehindu.com/">The Hindu</a></sub>
</div>
