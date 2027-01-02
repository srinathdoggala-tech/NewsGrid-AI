"""Paired Bayesian-surrogate + clue-tier + Thompson-sampling experiment, 3-arm ablation, and offline replay.

Runs 5 autonomous training rounds (Thompson sampling w_ts ~ N(w_map, Sigma) + 2-pass crossing-aware MC tier/layout selection)
followed by an unseen paired evaluation (default: 6 days, exporting the 3 most recent unseen days as deliverables/final-1..3.json).

Modes:
    NEWS_TIMEZONE=IST python -u surrogate_run.py                 # live run / resume from checkpoint
    NEWS_TIMEZONE=IST python -u surrogate_run.py --fresh --ablate-words
    python -u surrogate_run.py --replay                          # $0 offline re-derivation, deliverables & check_puzzle.py
"""
import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

import creator
import gemini
import metrics
import surrogate
from check_puzzle import check
from label import load_day
from learner import off_target, scores
from player import play_all, player_fingerprint, read_news

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
DELIV = ROOT / "deliverables"
NEWS_CACHE = ROOT / "data" / "news_cache"
DEFAULT_TRAIN = ["2026-12-22", "2026-12-23", "2026-12-24", "2026-12-25", "2026-12-26"]
DEFAULT_FINAL = ["2026-12-27", "2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31", "2027-01-01"]
BASE_MIX = json.loads((ROOT / "strategy.json").read_text(encoding="utf-8"))["mix"]


def _save(name, obj, directory=None):
    target_dir = directory or OUT
    target_dir.mkdir(parents=True, exist_ok=True)
    text = obj if isinstance(obj, str) else json.dumps(obj, indent=2, ensure_ascii=False)
    (target_dir / name).write_text(text, encoding="utf-8")


def _load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _load_day_cached(day):
    """Cache normalized day articles locally (gitignored) so interrupted/local reruns keep identical prompt hashes."""
    NEWS_CACHE.mkdir(parents=True, exist_ok=True)
    cache_file = NEWS_CACHE / f"{day}.json"
    if cache_file.exists():
        return _load_json(cache_file)
    articles = load_day(day)
    cache_file.write_text(json.dumps(articles, indent=2, ensure_ascii=False), encoding="utf-8")
    return articles


def _build_day(day):
    articles = _load_day_cached(day)
    memory = read_news(articles)
    stats = {}
    pool = creator.build_verified_pool(articles, {"mix": BASE_MIX, "rules": []}, stats=stats)
    return articles, memory, pool, stats


def _make_and_play(pool, articles, memory, w_vec, puzzle_id, seed, use_surrogate=True, force_tier1=False):
    puzzle, kinds, tier_map, mc_info, chosen_mix = creator.pack_from_pool(
        pool,
        {"mix": BASE_MIX, "rules": []},
        articles,
        puzzle_id,
        surrogate_w=(w_vec if use_surrogate else None),
        seed=seed,
        force_tier1=force_tier1,
    )
    puzzle["plays"] = play_all(puzzle, memory)
    errs = check(puzzle)
    if errs:
        raise SystemExit(f"{puzzle_id} failed check_puzzle.py: {errs}")
    return puzzle, tier_map, mc_info, chosen_mix


def _tier_counts(tier_map):
    return {f"t{k}": v for k, v in sorted(Counter((tier_map or {}).values()).items())}


def _shared_words(p1, p2):
    if not p1 or not p2:
        return None
    w1 = {w["answer"] for w in p1.get("words", [])}
    w2 = {w["answer"] for w in p2.get("words", [])}
    return len(w1 & w2)


def _export_deliverables(final_puzzles, report, improvement_md):
    """Export the 3 most recent unseen puzzles as deliverables/final-1..3.json with compliant puzzle_id."""
    DELIV.mkdir(parents=True, exist_ok=True)
    exported = []
    chosen = final_puzzles[-3:]
    for idx, src in enumerate(chosen, 1):
        out_puz = json.loads(json.dumps(src))
        out_puz["puzzle_id"] = f"final-{idx}"
        errs = check(out_puz)
        if errs:
            raise SystemExit(f"deliverables/final-{idx}.json failed check_puzzle.py: {errs}")
        out_path = DELIV / f"final-{idx}.json"
        _save(f"final-{idx}.json", out_puz, directory=DELIV)
        exported.append({
            "file": f"deliverables/final-{idx}.json",
            "puzzle_id": out_puz["puzzle_id"],
            "source_id": src["puzzle_id"],
            "news_date": out_puz["news_date"],
            "scores": scores(out_puz["plays"]),
            "off_target": off_target(out_puz["plays"]),
        })
    _save("improvement_log.md", improvement_md, directory=DELIV)
    _save("surrogate_improvement_log.md", improvement_md, directory=OUT)
    return exported


def _build_improvement_log(train_log, final_rows, report):
    """Machine-written improvement log covering every autonomous round of the Bayesian surrogate."""
    fnames = report["feature_names"]
    lines = [
        "# Improvement Log — Bayesian Surrogate + Clue-Tier Creator",
        "",
        "Written automatically by `surrogate_run.py`. Target: each persona solves **5 or 6 of 8** words (`off_target = 0` is perfect).",
        f"Model: `{report['model']}` · Player SHA-256: `{report['player_sha256'][:16]}...` · Prior: `w ~ N(0, 2I)`",
        "",
        "Each round evaluates on a brand-new day *before* fitting `w_map` on that round's observations (strictly out-of-sample pre-play Brier).",
        "",
    ]
    prev_w = [0.0] * len(fnames)
    for r in train_log:
        sc = r["scores"]
        w = r["w_map"]
        deltas = sorted(
            ((abs(w[i] - prev_w[i]), fnames[i], prev_w[i], w[i]) for i in range(len(fnames))),
            reverse=True,
        )[:4]
        delta_str = ", ".join(f"`{name}` {old:+.2f}→{new:+.2f}" for _, name, old, new in deltas)
        tc = _tier_counts(r.get("tiers_used"))
        lines.extend([
            f"## Round {r['round']}: {r['day']}",
            "",
            "| Persona | Solved | Off target |",
            "|---|---:|---:|",
            f"| sports_fan | {sc['sports_fan']} of 8 | {max(5 - sc['sports_fan'], sc['sports_fan'] - 6, 0)} |",
            f"| entertainment_fan | {sc['entertainment_fan']} of 8 | {max(5 - sc['entertainment_fan'], sc['entertainment_fan'] - 6, 0)} |",
            f"| current_affairs_fan | {sc['current_affairs_fan']} of 8 | {max(5 - sc['current_affairs_fan'], sc['current_affairs_fan'] - 6, 0)} |",
            "",
            f"- **Total off-target:** `{r['off_target']}` · **Pre-play Brier:** `{r['pre_play_brier']}` · **Cumulative observations:** `{r['n_obs_total']}`",
            f"- **Clue tiers selected:** `{tc}`",
            f"- **Largest `w_map` updates after round:** {delta_str}",
            "",
        ])
        prev_w = w

    td = report.get("tier_diagnostics", {})
    comp = report["comparison"]
    lines.extend([
        "## Frozen Unseen Evaluation Summary",
        "",
        f"- **Unseen days (`n = {len(final_rows)}`):** `{report['final_days'][0]}` to `{report['final_days'][-1]}`",
        f"- **Baseline (`w=0`, tier 1) → Surrogate (`w_map`, tiers 1–3 + exact 256-state DP):** "
        f"`{comp['first']['mean_off_target_per_puzzle']:.2f}` → **`{comp['learned']['mean_off_target_per_puzzle']:.2f}`** off-target "
        f"(`{comp['first']['target_hit_rate']:.0%}` → **`{comp['learned']['target_hit_rate']:.0%}`** on-target)",
        f"- **Calibration on `sfinal`:** Brier `{report['mean_brier_surrogate']:.4f}` vs constant base-rate `{report['mean_brier_base_rate_sfinal']:.4f}` "
        f"(**BSS `+{report['brier_skill_vs_base_rate']:.1%}`**), coin-flip `w=0`: `{report['mean_brier_zero']:.4f}`",
        f"- **OOD calibration on `sbase`:** Brier `{report['mean_brier_surrogate_sbase']:.4f}` vs base-rate `{report['mean_brier_base_rate_sbase']:.4f}`",
        f"- **Tier weight check:** `tier2 = {td.get('tier2_weight')}`, `tier3 = {td.get('tier3_weight')}`, "
        f"`strict_monotonic = {td.get('strict_monotonic')}`",
        "",
    ])
    if report.get("ablation_3arm"):
        ab = report["ablation_3arm"]
        lines.extend([
            "### 3-Arm Live Ablation (Word Selection vs. Tier Selection)",
            "",
            "| Arm | Mean off-target | On-target rate | Mean solved |",
            "|---|---:|---:|---:|",
            f"| `sbase` (`w=0`, tier 1) | {ab['sbase']['mean_off_target']:.2f} | {ab['sbase']['in_band_rate']:.0%} | {ab['sbase']['mean_solved']:.2f} |",
            f"| `sword` (`w_map`, tier 1 only) | {ab['sword']['mean_off_target']:.2f} | {ab['sword']['in_band_rate']:.0%} | {ab['sword']['mean_solved']:.2f} |",
            f"| `sfinal` (`w_map`, tiers 1–3) | **{ab['sfinal']['mean_off_target']:.2f}** | **{ab['sfinal']['in_band_rate']:.0%}** | **{ab['sfinal']['mean_solved']:.2f}** |",
            "",
        ])
    return "\n".join(lines)


def _summarize_arm(puzzles):
    offs = [off_target(p["plays"]) for p in puzzles]
    all_s = [pl["words_solved"] for p in puzzles for pl in p["plays"]]
    hits = sum(1 for s in all_s if 5 <= s <= 6)
    return {
        "n_puzzles": len(puzzles),
        "mean_off_target": round(sum(offs) / len(offs), 3),
        "in_band_rate": round(hits / len(all_s), 3),
        "target_hits": hits,
        "total_plays": len(all_s),
        "mean_solved": round(sum(all_s) / len(all_s), 3),
    }


def _hl_map_for_puzzle(puzzle, pool, tier_map):
    return {
        w["id"]: float((pool.get(w["answer"], {}).get("hl_solvable") or {}).get(int((tier_map or {}).get(w["id"], 1)), 0.0))
        for w in puzzle["words"]
    }


def _finalize(model, train_days, final_days, train_log, comp_rows, base_puzzles, word_puzzles, final_puzzles, fp, usage, replay_mode=False, creator_model=None, player_model=None):
    summary = metrics.summarize_comparison(comp_rows)
    all_xb, all_yb = [], []
    all_xs, all_ys = [], []
    for p, r in zip(base_puzzles, comp_rows):
        xb, yb = surrogate.puzzle_observations(p, word_tiers={w["id"]: 1 for w in p["words"]}, hl_solvable_map=r.get("hl_solvable_sbase"))
        all_xb.extend(xb)
        all_yb.extend(yb)
    for p, r in zip(final_puzzles, comp_rows):
        xs, ys = surrogate.puzzle_observations(p, word_tiers=r.get("tiers_surrogate"), hl_solvable_map=r.get("hl_solvable_sfinal"))
        all_xs.extend(xs)
        all_ys.extend(ys)

    zero_w = [0.0] * surrogate.DIM
    brier_sfinal = surrogate.brier_from_rows(all_xs, all_ys, model["w_map"])
    brier_zero_sfinal = surrogate.brier_from_rows(all_xs, all_ys, zero_w)
    brier_base_rate_sfinal = surrogate.base_rate_brier(all_ys)
    bss_sfinal = surrogate.brier_skill_score(brier_sfinal, brier_base_rate_sfinal)

    brier_sbase = surrogate.brier_from_rows(all_xb, all_yb, model["w_map"])
    brier_base_rate_sbase = surrogate.base_rate_brier(all_yb)
    bss_sbase = surrogate.brier_skill_score(brier_sbase, brier_base_rate_sbase)

    brier_sword, brier_base_rate_sword, bss_sword = None, None, None
    ablation_3arm = None
    if word_puzzles and len(word_puzzles) == len(final_puzzles):
        all_xw, all_yw = [], []
        for wp, r in zip(word_puzzles, comp_rows):
            xw, yw = surrogate.puzzle_observations(wp, word_tiers={w["id"]: 1 for w in wp["words"]}, hl_solvable_map=r.get("hl_solvable_sword"))
            all_xw.extend(xw)
            all_yw.extend(yw)
        brier_sword = surrogate.brier_from_rows(all_xw, all_yw, model["w_map"])
        brier_base_rate_sword = surrogate.base_rate_brier(all_yw)
        bss_sword = surrogate.brier_skill_score(brier_sword, brier_base_rate_sword)
        word_comp = [
            {"day": r["day"], "first": r["first"], "learned": [scores(wp["plays"])]}
            for r, wp in zip(comp_rows, word_puzzles)
        ]
        tier_comp = [
            {"day": r["day"], "first": [scores(wp["plays"])], "learned": r["learned"]}
            for r, wp in zip(comp_rows, word_puzzles)
        ]
        ablation_3arm = {
            "sbase": _summarize_arm(base_puzzles),
            "sword": _summarize_arm(word_puzzles),
            "sfinal": _summarize_arm(final_puzzles),
            "brier_sword_ood": round(brier_sword, 4),
            "brier_base_rate_sword": round(brier_base_rate_sword, 4),
            "bss_sword": round(bss_sword, 4),
            "sbase_vs_sword": metrics.summarize_comparison(word_comp)["delta"],
            "sword_vs_sfinal": metrics.summarize_comparison(tier_comp)["delta"],
        }

    # Check clue hygiene across final puzzles
    cross_repeats = metrics.cross_day_repeats(final_puzzles)
    train_answers = {w["answer"] for i in range(1, len(train_days) + 1) if (OUT / f"sround-{i}.json").exists() for w in _load_json(OUT / f"sround-{i}.json")["words"]}
    final_answers = {w["answer"] for p in final_puzzles for w in p["words"]}

    report = {
        "player_sha256": fp,
        "model": creator_model or (usage.get("by_model") and next(iter(usage["by_model"]))) or gemini.get_model(),
        "creator_model": creator_model or gemini.get_model(),
        "player_model": player_model or gemini.get_player_model(),
        "scorer": "exact_256_dp",
        "replay_mode": replay_mode,
        "train_days": train_days,
        "final_days": final_days,
        "feature_names": list(surrogate.FEATURE_NAMES),
        "final_w_map": [round(v, 4) for v in model["w_map"]],
        "tier_diagnostics": surrogate.tier_diagnostics(model["w_map"]),
        "n_obs_train": model["n_obs"],
        "train_rounds": train_log,
        "final_days_detail": comp_rows,
        "comparison": summary,
        "ablation_3arm": ablation_3arm,
        "mean_brier_zero": round(brier_zero_sfinal, 4),
        "mean_brier_base_rate_sfinal": round(brier_base_rate_sfinal, 4),
        "mean_brier_surrogate": round(brier_sfinal, 4),
        "brier_skill_vs_base_rate": round(bss_sfinal, 4),
        "mean_brier_base_rate_sbase": round(brier_base_rate_sbase, 4),
        "mean_brier_surrogate_sbase": round(brier_sbase, 4),
        "brier_skill_vs_base_rate_sbase": round(bss_sbase, 4),
        "cross_day_repeats_final": cross_repeats,
        "train_final_overlap": sorted(train_answers & final_answers),
        "gemini_usage": usage,
    }
    improvement_md = _build_improvement_log(train_log, comp_rows, report)
    exported = _export_deliverables(final_puzzles, report, improvement_md)
    report["exported_deliverables"] = exported
    _save("surrogate_eval.json", report)

    sig = summary["delta"]["significance"]
    lines = [
        "# Bayesian Surrogate + Clue-Tier Evaluation\n",
        f"Creator model: `{report['creator_model']}` · Player model: `{report['player_model']}` · Scorer: `{report['scorer']}` · "
        f"Player SHA-256: `{fp[:16]}...` · Days: `n={len(final_days)}` unseen · "
        f"LLM cache files: `{sum(1 for f in gemini.CACHE_DIR.rglob('*.json')) if gemini.CACHE_DIR.exists() else 0}` · "
        f"Replay: `{replay_mode}`\n",
        "| Arm | Mean off-target | On-target rate | Mean solved | Held-out Brier | Base-rate Brier | BSS |",
        "|---|---:|---:|---:|---:|---:|---:|",
        f"| Baseline (`w=0`, tier 1) | **{summary['first']['mean_off_target_per_puzzle']:.2f}** | {summary['first']['target_hit_rate']:.0%} ({summary['first']['total_target_hits']}/{summary['first']['total_persona_plays']}) | {summary['first']['mean_words_solved']:.2f} | {brier_sbase:.4f} (OOD `w_map`) | {brier_base_rate_sbase:.4f} | {bss_sbase:+.1%} |",
    ]
    if ablation_3arm:
        sw = ablation_3arm["sword"]
        lines.append(f"| Surrogate words only (`w_map`, tier 1) | **{sw['mean_off_target']:.2f}** | {sw['in_band_rate']:.0%} ({sw['target_hits']}/{sw['total_plays']}) | {sw['mean_solved']:.2f} | {brier_sword:.4f} (OOD `w_map`) | {brier_base_rate_sword:.4f} | {bss_sword:+.1%} |")
    lines.append(
        f"| Surrogate full (`w_map`, tiers 1–3 + exact 256-state DP) | **{summary['learned']['mean_off_target_per_puzzle']:.2f}** | {summary['learned']['target_hit_rate']:.0%} ({summary['learned']['total_target_hits']}/{summary['learned']['total_persona_plays']}) | {summary['learned']['mean_words_solved']:.2f} | **{brier_sfinal:.4f}** | {brier_base_rate_sfinal:.4f} | **{bss_sfinal:+.1%}** |"
    )
    lines.extend([
        "",
        f"Paired delta (`sbase → sfinal`): **`{sig['mean_diff']:+.3f}`** off-target · 95% CI `[{sig['ci95_low']:+.2f}, {sig['ci95_high']:+.2f}]` · exact sign-flip `p = {sig['permutation_p']:.4f}` (`n = {sig['n_pairs']}` days).",
        f"Coin-flip reference (`w=0`): `{brier_zero_sfinal:.4f}` · Cross-day repeats: `{len(cross_repeats)}` · Train/final overlap: `{len(report['train_final_overlap'])}`.",
        f"Exported submission puzzles: {', '.join('`' + e['file'] + '` (' + e['news_date'] + ')' for e in exported)}.",
    ])
    _save("surrogate_eval.md", "\n".join(lines) + "\n")
    print("\n" + "\n".join(lines), flush=True)


def run_replay():
    """$0 offline replay: re-fit the Bayesian surrogate round-by-round from saved sround/sbase/sword/sfinal puzzles,
    verify every puzzle via check_puzzle.py, recompute 2-pass MC predictions & Brier skill scores, and regenerate
    surrogate_eval.json/.md, deliverables/improvement_log.md, and deliverables/final-1..3.json. Zero HTTP calls."""
    st_path = OUT / "surrogate_state.json"
    ev_path = OUT / "surrogate_eval.json"
    meta = _load_json(st_path) if st_path.exists() else _load_json(ev_path)
    train_days = meta["train_days"]
    final_days = meta["final_days"]
    old_train = meta.get("train_log") or meta.get("train_rounds") or []
    old_comp = meta.get("comp_rows") or meta.get("final_days_detail") or []
    cache_files = sum(1 for _ in gemini.CACHE_DIR.rglob("*.json")) if gemini.CACHE_DIR.exists() else 0

    X_all, y_all = [], []
    model = surrogate.fit_map([], [])
    train_log = []
    for r_idx, day in enumerate(train_days, 1):
        p = _load_json(OUT / f"sround-{r_idx}.json")
        errs = check(p)
        if errs:
            raise SystemExit(f"Replay check failed for sround-{r_idx}.json: {errs}")
        t_map = old_train[r_idx - 1].get("tiers_used", {}) if r_idx - 1 < len(old_train) else {}
        hl_tr = old_train[r_idx - 1].get("hl_solvable") if r_idx - 1 < len(old_train) else None
        xr, yr = surrogate.puzzle_observations(p, word_tiers=t_map, hl_solvable_map=hl_tr)
        pre_brier = surrogate.brier_from_rows(xr, yr, model["w_map"])
        X_all.extend(xr)
        y_all.extend(yr)
        model = surrogate.fit_map(X_all, y_all)
        tr_entry = {
            "round": r_idx,
            "day": day,
            "scores": scores(p["plays"]),
            "off_target": off_target(p["plays"]),
            "pre_play_brier": round(pre_brier, 4) if pre_brier is not None else None,
            "n_obs_total": model["n_obs"],
            "tiers_used": t_map,
            "w_map": [round(v, 4) for v in model["w_map"]],
        }
        if hl_tr:
            tr_entry["hl_solvable"] = hl_tr
        train_log.append(tr_entry)

    zero_w = [0.0] * surrogate.DIM
    base_puzzles, word_puzzles, final_puzzles, comp_rows = [], [], [], []
    for f_idx, day in enumerate(final_days, 1):
        p_base = _load_json(OUT / f"sbase-{f_idx}.json")
        p_surr = _load_json(OUT / f"sfinal-{f_idx}.json")
        for pid, puz in ((f"sbase-{f_idx}", p_base), (f"sfinal-{f_idx}", p_surr)):
            errs = check(puz)
            if errs:
                raise SystemExit(f"Replay check failed for {pid}.json: {errs}")
        wp_path = OUT / f"sword-{f_idx}.json"
        p_word = _load_json(wp_path) if wp_path.exists() else None
        if p_word is not None:
            errs = check(p_word)
            if errs:
                raise SystemExit(f"Replay check failed for sword-{f_idx}.json: {errs}")
            word_puzzles.append(p_word)
        base_puzzles.append(p_base)
        final_puzzles.append(p_surr)

        t_surr = old_comp[f_idx - 1].get("tiers_surrogate", {}) if f_idx - 1 < len(old_comp) else {}
        hl_sb = old_comp[f_idx - 1].get("hl_solvable_sbase") if f_idx - 1 < len(old_comp) else None
        hl_sw = old_comp[f_idx - 1].get("hl_solvable_sword") if f_idx - 1 < len(old_comp) else None
        hl_sf = old_comp[f_idx - 1].get("hl_solvable_sfinal") if f_idx - 1 < len(old_comp) else None
        xb, yb = surrogate.puzzle_observations(p_base, word_tiers={w["id"]: 1 for w in p_base["words"]}, hl_solvable_map=hl_sb)
        xs, ys = surrogate.puzzle_observations(p_surr, word_tiers=t_surr, hl_solvable_map=hl_sf)
        clues_s = {w["id"]: w["clue"] for w in p_surr["words"]}
        hl_s = {w["id"]: w["source"]["title"] for w in p_surr["words"]}
        dp_s = surrogate.exact_dp_score_layout(p_surr["words"], t_surr, clues_s, hl_s, model["w_map"], hl_solvable_map=hl_sf)
        mc_2p = surrogate.mc_score_layout(p_surr["words"], t_surr, clues_s, hl_s, model["w_map"], n_mc=300, seed=200 + f_idx, pass_mode="two_pass", hl_solvable_map=hl_sf)
        mc_1p = surrogate.mc_score_layout(p_surr["words"], t_surr, clues_s, hl_s, model["w_map"], n_mc=300, seed=200 + f_idx, pass_mode="one_pass", hl_solvable_map=hl_sf)
        row = {
            "day": day,
            "first": [scores(p_base["plays"])],
            "learned": [scores(p_surr["plays"])],
            "shared_base_vs_final": _shared_words(p_base, p_surr),
            "brier_zero": round(surrogate.brier_from_rows(xs, ys, zero_w), 4),
            "brier_base_rate": round(surrogate.base_rate_brier(ys), 4),
            "brier_surrogate": round(surrogate.brier_from_rows(xs, ys, model["w_map"]), 4),
            "brier_zero_sbase": round(surrogate.brier_from_rows(xb, yb, zero_w), 4),
            "brier_base_rate_sbase": round(surrogate.base_rate_brier(yb), 4),
            "brier_surrogate_sbase": round(surrogate.brier_from_rows(xb, yb, model["w_map"]), 4),
            "tiers_surrogate": t_surr,
            "dp_predicted_in_band": round(dp_s["in_band_rate"], 4),
            "dp_predicted_off_target": round(dp_s["mean_off_target"], 4),
            "mc_predicted_in_band": mc_2p["in_band_rate"],
            "mc_predicted_in_band_one_pass": mc_1p["in_band_rate"],
        }
        if hl_sb:
            row["hl_solvable_sbase"] = hl_sb
        if hl_sw:
            row["hl_solvable_sword"] = hl_sw
        if hl_sf:
            row["hl_solvable_sfinal"] = hl_sf
        if p_word is not None:
            row["word_only"] = [scores(p_word["plays"])]
            row["shared_word_vs_final"] = _shared_words(p_word, p_surr)
        comp_rows.append(row)

    # Preserve exact live-run training observations (computed over full daily corpus) when saved in state
    if meta.get("X_all") and meta.get("y_all") and len(meta["X_all"]) == len(meta["y_all"]):
        model = surrogate.fit_map(meta["X_all"], meta["y_all"])
    prev_ev = _load_json(ev_path) if ev_path.exists() else {}
    saved_creator = meta.get("model") or prev_ev.get("creator_model") or gemini.get_model()
    saved_player = meta.get("player_model") or prev_ev.get("player_model") or gemini.get_player_model()
    usage = prev_ev.get("gemini_usage", {"calls": 0, "cache_hits": 0, "errors": 0, "by_model": {saved_creator: 0}})
    fp = prev_ev.get("player_sha256") or player_fingerprint()
    print(f"=== OFFLINE REPLAY ($0, 0 HTTP calls, {cache_files} files in data/llm_cache/, player_sha256={fp[:12]}...) ===", flush=True)
    _finalize(model, train_days, final_days, train_log, comp_rows, base_puzzles, word_puzzles, final_puzzles, fp, usage, replay_mode=True, creator_model=saved_creator, player_model=saved_player)
    print(f"Replay complete: verified {len(train_log)} train + {len(base_puzzles)} base + {len(word_puzzles)} word-only + {len(final_puzzles)} final puzzles, plus deliverables/final-1..3.json.", flush=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Bayesian surrogate crossword loop + 3-arm ablation + offline replay")
    parser.add_argument("--replay", action="store_true", help="Re-derive all Bayesian fits, metrics, and deliverables offline ($0, 0 HTTP calls)")
    parser.add_argument("--fresh", action="store_true", help="Ignore surrogate_state.json checkpoint and start a fresh live run")
    parser.add_argument("--ablate-words", action="store_true", help="Add sword-1..K (surrogate word/layout selection + tier 1 only) arm")
    parser.add_argument("--train-days", nargs=5, default=DEFAULT_TRAIN, help="5 training dates YYYY-MM-DD")
    parser.add_argument("--final-days", nargs="+", default=DEFAULT_FINAL, help="3+ unseen evaluation dates YYYY-MM-DD")
    args = parser.parse_args()

    if args.replay:
        run_replay()
        return

    train_days = list(args.train_days)
    final_days = list(args.final_days)
    fp = player_fingerprint()
    rng = random.Random(42)

    X_all, y_all = [], []
    model = surrogate.fit_map([], [])
    train_log = []
    used_answers = set()
    state_path = OUT / "surrogate_state.json"
    done_train, done_final = 0, 0
    comp_rows = []
    if state_path.exists() and not args.fresh:
        st = _load_json(state_path)
        if st.get("model") == gemini.get_model() and st.get("player_model", st.get("model")) == gemini.get_player_model() and st.get("feature_names", list(surrogate.FEATURE_NAMES)) == list(surrogate.FEATURE_NAMES) and st.get("train_days") == train_days and st.get("final_days") == final_days:
            X_all, y_all = st["X_all"], st["y_all"]
            model = surrogate.fit_map(X_all, y_all)
            train_log = st["train_log"]
            used_answers = set(st["used_answers"])
            done_train = st["done_train"]
            comp_rows = st.get("comp_rows", [])
            done_final = len(comp_rows)
            print(f"Resuming surrogate_run after train={done_train}/{len(train_days)}, final={done_final}/{len(final_days)}", flush=True)

    print(f"=== Bayesian Surrogate + Clue-Tier Loop (model={gemini.get_model()}, player_sha256={fp[:12]}..., ablate_words={args.ablate_words}) ===", flush=True)
    for r_idx, day in enumerate(train_days, 1):
        if r_idx <= done_train:
            continue
        print(f"\n[Surrogate Train {r_idx}/{len(train_days)}] {day}...", flush=True)
        articles, memory, pool, cstats = _build_day(day)
        clean_pool = {a: e for a, e in pool.items() if a not in used_answers}
        if len(clean_pool) >= 16:
            pool = clean_pool
        w_ts = surrogate.sample_weights(model, rng)
        puzzle, tier_map, mc_info, chosen_mix = _make_and_play(
            pool, articles, memory, w_ts, f"sround-{r_idx}", seed=r_idx, use_surrogate=True
        )
        _save(f"sround-{r_idx}.json", puzzle)
        all_hl = [a["title"] for a in articles]
        hl_tr = _hl_map_for_puzzle(puzzle, pool, tier_map)
        xr, yr = surrogate.puzzle_observations(puzzle, word_tiers=tier_map, all_headlines=all_hl, hl_solvable_map=hl_tr)
        pre_brier = surrogate.brier_from_rows(xr, yr, model["w_map"])
        X_all.extend(xr)
        y_all.extend(yr)
        model = surrogate.fit_map(X_all, y_all)
        used_answers.update(w["answer"] for w in puzzle["words"])
        ot = off_target(puzzle["plays"])
        train_log.append({
            "round": r_idx,
            "day": day,
            "scores": scores(puzzle["plays"]),
            "off_target": ot,
            "pre_play_brier": round(pre_brier, 4) if pre_brier is not None else None,
            "n_obs_total": model["n_obs"],
            "tiers_used": tier_map,
            "hl_solvable": hl_tr,
            "w_map": [round(v, 4) for v in model["w_map"]],
        })
        done_train = r_idx
        _save("surrogate_state.json", {
            "model": gemini.get_model(), "player_model": gemini.get_player_model(),
            "feature_names": list(surrogate.FEATURE_NAMES),
            "train_days": train_days, "final_days": final_days,
            "X_all": X_all, "y_all": y_all, "train_log": train_log,
            "used_answers": sorted(used_answers), "done_train": done_train, "comp_rows": comp_rows,
        })
        print(f"  sround-{r_idx}: {scores(puzzle['plays'])} | off={ot} | pre_brier={pre_brier:.3f} | n_obs={model['n_obs']} | calls={gemini.used['calls']} hits={gemini.used.get('cache_hits',0)}", flush=True)

    zero_w = [0.0] * surrogate.DIM
    for f_idx, day in enumerate(final_days, 1):
        if f_idx <= done_final:
            continue
        print(f"\n[Surrogate Final {f_idx}/{len(final_days)}] {day}...", flush=True)
        articles, memory, pool, cstats = _build_day(day)
        clean_pool = {a: e for a, e in pool.items() if a not in used_answers}
        if len(clean_pool) >= 16:
            pool = clean_pool
        all_hl = [a["title"] for a in articles]

        p_base, t_base, _, _ = _make_and_play(pool, articles, memory, zero_w, f"sbase-{f_idx}", seed=100 + f_idx, use_surrogate=False)
        _save(f"sbase-{f_idx}.json", p_base)
        p_word = None
        if args.ablate_words:
            p_word, t_word, _, _ = _make_and_play(pool, articles, memory, model["w_map"], f"sword-{f_idx}", seed=200 + f_idx, use_surrogate=True, force_tier1=True)
            _save(f"sword-{f_idx}.json", p_word)
        p_surr, t_surr, mc_surr, _ = _make_and_play(pool, articles, memory, model["w_map"], f"sfinal-{f_idx}", seed=200 + f_idx, use_surrogate=True, force_tier1=False)
        used_answers.update(w["answer"] for w in p_surr["words"])
        _save(f"sfinal-{f_idx}.json", p_surr)

        hl_sb = _hl_map_for_puzzle(p_base, pool, t_base)
        hl_sw = _hl_map_for_puzzle(p_word, pool, {w["id"]: 1 for w in p_word["words"]}) if p_word else None
        hl_sf = _hl_map_for_puzzle(p_surr, pool, t_surr)
        xb, yb = surrogate.puzzle_observations(p_base, word_tiers=t_base, all_headlines=all_hl, hl_solvable_map=hl_sb)
        xs, ys = surrogate.puzzle_observations(p_surr, word_tiers=t_surr, all_headlines=all_hl, hl_solvable_map=hl_sf)
        row = {
            "day": day,
            "first": [scores(p_base["plays"])],
            "learned": [scores(p_surr["plays"])],
            "shared_base_vs_final": _shared_words(p_base, p_surr),
            "brier_zero": round(surrogate.brier_from_rows(xs, ys, zero_w), 4),
            "brier_base_rate": round(surrogate.base_rate_brier(ys), 4),
            "brier_surrogate": round(surrogate.brier_from_rows(xs, ys, model["w_map"]), 4),
            "brier_zero_sbase": round(surrogate.brier_from_rows(xb, yb, zero_w), 4),
            "brier_base_rate_sbase": round(surrogate.base_rate_brier(yb), 4),
            "brier_surrogate_sbase": round(surrogate.brier_from_rows(xb, yb, model["w_map"]), 4),
            "tiers_surrogate": t_surr,
            "hl_solvable_sbase": hl_sb,
            "hl_solvable_sfinal": hl_sf,
            "dp_predicted_in_band": round(mc_surr["in_band_rate"], 4) if mc_surr else None,
            "dp_predicted_off_target": round(mc_surr["mean_off_target"], 4) if mc_surr else None,
            "mc_predicted_in_band": round(mc_surr["in_band_rate"], 4) if mc_surr else None,
        }
        if p_word is not None:
            row["word_only"] = [scores(p_word["plays"])]
            row["hl_solvable_sword"] = hl_sw
            row["shared_word_vs_final"] = _shared_words(p_word, p_surr)
        comp_rows.append(row)
        _save("surrogate_state.json", {
            "model": gemini.get_model(), "player_model": gemini.get_player_model(),
            "feature_names": list(surrogate.FEATURE_NAMES),
            "train_days": train_days, "final_days": final_days,
            "X_all": X_all, "y_all": y_all, "train_log": train_log,
            "used_answers": sorted(used_answers), "done_train": done_train, "comp_rows": comp_rows,
        })
        w_msg = f" | sword-{f_idx}: {scores(p_word['plays'])} (off={off_target(p_word['plays'])})" if p_word else ""
        print(f"  sbase-{f_idx}: {scores(p_base['plays'])} (off={off_target(p_base['plays'])}){w_msg} | sfinal-{f_idx}: {scores(p_surr['plays'])} (off={off_target(p_surr['plays'])}) | calls={gemini.used['calls']} hits={gemini.used.get('cache_hits',0)}", flush=True)

    base_puzzles = [_load_json(OUT / f"sbase-{i}.json") for i in range(1, len(final_days) + 1)]
    word_puzzles = [_load_json(OUT / f"sword-{i}.json") for i in range(1, len(final_days) + 1) if (OUT / f"sword-{i}.json").exists()]
    final_puzzles = [_load_json(OUT / f"sfinal-{i}.json") for i in range(1, len(final_days) + 1)]
    _finalize(model, train_days, final_days, train_log, comp_rows, base_puzzles, word_puzzles, final_puzzles, fp, gemini.used, replay_mode=False)


if __name__ == "__main__":
    main()
