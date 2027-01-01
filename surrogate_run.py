"""Paired Bayesian-surrogate + clue-tier + Thompson-sampling experiment with committed LLM replay cache.

Runs 5 autonomous training rounds (Thompson sampling w_ts ~ N(w_map, Sigma) + crossing-aware MC tier/layout selection)
followed by a 3-day unseen paired evaluation (uncalibrated w=0 tier-1 baseline vs frozen w_map surrogate) on the
EXACT same verified candidate banks and persona memories. Every LLM call is cached in data/llm_cache/ for $0 offline replay.

Run:
    NEWS_TIMEZONE=IST python -u surrogate_run.py
"""
import json
import random
import sys
from pathlib import Path

import creator
import gemini
import metrics
import news
import surrogate
from check_puzzle import LIMIT, check
from label import load_day
from learner import off_target, scores
from player import play_all, player_fingerprint, read_news

OUT = Path(__file__).with_name("results")
DEFAULT_TRAIN = ["2026-12-25", "2026-12-26", "2026-12-27", "2026-12-28", "2026-12-29"]
DEFAULT_FINAL = ["2026-12-30", "2026-12-31", "2027-01-01"]
BASE_MIX = json.loads(Path(__file__).with_name("strategy.json").read_text(encoding="utf-8"))["mix"]
REPEATS = 1


def _save(name, obj):
    OUT.mkdir(exist_ok=True)
    text = obj if isinstance(obj, str) else json.dumps(obj, indent=2, ensure_ascii=False)
    (OUT / name).write_text(text, encoding="utf-8")


def _build_day(day):
    articles = load_day(day)
    memory = read_news(articles)
    stats = {}
    pool = creator.build_verified_pool(articles, {"mix": BASE_MIX, "rules": []}, stats=stats)
    return articles, memory, pool, stats


def _make_and_play(pool, articles, memory, w_vec, puzzle_id, seed, use_surrogate=True):
    puzzle, kinds, tier_map, mc_info, chosen_mix = creator.pack_from_pool(
        pool,
        {"mix": BASE_MIX, "rules": []},
        articles,
        puzzle_id,
        surrogate_w=(w_vec if use_surrogate else None),
        seed=seed,
    )
    puzzle["plays"] = play_all(puzzle, memory)
    errs = check(puzzle)
    if errs:
        raise SystemExit(f"{puzzle_id} failed check_puzzle.py: {errs}")
    return puzzle, tier_map, mc_info, chosen_mix


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    train_days = sys.argv[1:6] if len(sys.argv) >= 9 else DEFAULT_TRAIN
    final_days = sys.argv[6:9] if len(sys.argv) >= 9 else DEFAULT_FINAL
    fp = player_fingerprint()
    rng = random.Random(42)

    X_all, y_all = [], []
    model = surrogate.fit_map([], [])
    train_log = []
    used_answers = set()
    state_path = OUT / "surrogate_state.json"
    done_train, done_final = 0, 0
    comp_rows = []
    if state_path.exists():
        st = json.loads(state_path.read_text(encoding="utf-8"))
        if st.get("model") == gemini.get_model() and st.get("train_days") == train_days and st.get("final_days") == final_days:
            X_all, y_all = st["X_all"], st["y_all"]
            model = surrogate.fit_map(X_all, y_all)
            train_log = st["train_log"]
            used_answers = set(st["used_answers"])
            done_train = st["done_train"]
            comp_rows = st.get("comp_rows", [])
            done_final = len(comp_rows)
            print(f"Resuming surrogate_run after train={done_train}/5, final={done_final}/3", flush=True)

    print(f"=== Bayesian Surrogate + Clue-Tier Loop (model={gemini.get_model()}, player_sha256={fp[:12]}...) ===", flush=True)
    for r_idx, day in enumerate(train_days, 1):
        if r_idx <= done_train:
            continue
        print(f"\n[Surrogate Train {r_idx}/5] {day}...", flush=True)
        articles, memory, pool, cstats = _build_day(day)
        # Filter cross-day repeats only if enough pool remains
        clean_pool = {a: e for a, e in pool.items() if a not in used_answers}
        if len(clean_pool) >= 16:
            pool = clean_pool
        w_ts = surrogate.sample_weights(model, rng)
        puzzle, tier_map, mc_info, chosen_mix = _make_and_play(
            pool, articles, memory, w_ts, f"sround-{r_idx}", seed=r_idx, use_surrogate=True
        )
        _save(f"sround-{r_idx}.json", puzzle)
        all_hl = [a["title"] for a in articles]
        xr, yr = surrogate.puzzle_observations(puzzle, word_tiers=tier_map, all_headlines=all_hl)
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
            "w_map": [round(v, 4) for v in model["w_map"]],
        })
        done_train = r_idx
        _save("surrogate_state.json", {
            "model": gemini.get_model(), "train_days": train_days, "final_days": final_days,
            "X_all": X_all, "y_all": y_all, "train_log": train_log,
            "used_answers": sorted(used_answers), "done_train": done_train, "comp_rows": comp_rows,
        })
        print(f"  sround-{r_idx}: {scores(puzzle['plays'])} | off={ot} | pre_brier={pre_brier:.3f} | n_obs={model['n_obs']} | calls={gemini.used['calls']} hits={gemini.used.get('cache_hits',0)}", flush=True)

    # Frozen evaluation on unseen final days (exact same pools & persona memories for fair paired comparison)
    zero_w = [0.0] * surrogate.DIM
    for f_idx, day in enumerate(final_days, 1):
        if f_idx <= done_final:
            continue
        print(f"\n[Surrogate Final {f_idx}/3] {day}...", flush=True)
        articles, memory, pool, cstats = _build_day(day)
        clean_pool = {a: e for a, e in pool.items() if a not in used_answers}
        if len(clean_pool) >= 16:
            pool = clean_pool
        all_hl = [a["title"] for a in articles]

        p_base, t_base, _, _ = _make_and_play(pool, articles, memory, zero_w, f"sbase-{f_idx}", seed=100 + f_idx, use_surrogate=False)
        p_surr, t_surr, mc_surr, _ = _make_and_play(pool, articles, memory, model["w_map"], f"sfinal-{f_idx}", seed=200 + f_idx, use_surrogate=True)
        used_answers.update(w["answer"] for w in p_surr["words"])
        _save(f"sbase-{f_idx}.json", p_base)
        _save(f"sfinal-{f_idx}.json", p_surr)

        xb, yb = surrogate.puzzle_observations(p_base, word_tiers=t_base, all_headlines=all_hl)
        xs, ys = surrogate.puzzle_observations(p_surr, word_tiers=t_surr, all_headlines=all_hl)
        comp_rows.append({
            "day": day,
            "first": [scores(p_base["plays"])],
            "learned": [scores(p_surr["plays"])],
            "brier_zero": round(surrogate.brier_from_rows(xs, ys, zero_w), 4),
            "brier_surrogate": round(surrogate.brier_from_rows(xs, ys, model["w_map"]), 4),
            "tiers_surrogate": t_surr,
            "mc_predicted_in_band": mc_surr["in_band_rate"] if mc_surr else None,
        })
        _save("surrogate_state.json", {
            "model": gemini.get_model(), "train_days": train_days, "final_days": final_days,
            "X_all": X_all, "y_all": y_all, "train_log": train_log,
            "used_answers": sorted(used_answers), "done_train": done_train, "comp_rows": comp_rows,
        })
        print(f"  sbase-{f_idx}: {scores(p_base['plays'])} (off={off_target(p_base['plays'])}) | sfinal-{f_idx}: {scores(p_surr['plays'])} (off={off_target(p_surr['plays'])}) | calls={gemini.used['calls']} hits={gemini.used.get('cache_hits',0)}", flush=True)

    summary = metrics.summarize_comparison(comp_rows)
    mean_b0 = sum(r["brier_zero"] for r in comp_rows) / len(comp_rows)
    mean_bs = sum(r["brier_surrogate"] for r in comp_rows) / len(comp_rows)
    report = {
        "player_sha256": fp,
        "model": gemini.get_model(),
        "train_days": train_days,
        "final_days": final_days,
        "feature_names": list(surrogate.FEATURE_NAMES),
        "final_w_map": [round(v, 4) for v in model["w_map"]],
        "n_obs_train": model["n_obs"],
        "train_rounds": train_log,
        "final_days_detail": comp_rows,
        "comparison": summary,
        "mean_brier_zero": round(mean_b0, 4),
        "mean_brier_surrogate": round(mean_bs, 4),
        "gemini_usage": gemini.used,
    }
    _save("surrogate_eval.json", report)
    lines = [
        "# Bayesian Surrogate + Clue-Tier Evaluation\n",
        f"Model: `{gemini.get_model()}` · Player SHA-256: `{fp[:16]}...` · LLM cache hits: `{gemini.used.get('cache_hits', 0)}`\n",
        "| Arm | Mean off-target | On-target rate | Mean solved | Held-out Brier |",
        "|---|---:|---:|---:|---:|",
        f"| Baseline (`w=0`, tier 1) | **{summary['first']['mean_off_target_per_puzzle']:.2f}** | {summary['first']['target_hit_rate']:.0%} ({summary['first']['total_target_hits']}/{summary['first']['total_persona_plays']}) | {summary['first']['mean_words_solved']:.2f} | {mean_b0:.4f} |",
        f"| Surrogate (`w_map`, tiers 1–3 + MC) | **{summary['learned']['mean_off_target_per_puzzle']:.2f}** | {summary['learned']['target_hit_rate']:.0%} ({summary['learned']['total_target_hits']}/{summary['learned']['total_persona_plays']}) | {summary['learned']['mean_words_solved']:.2f} | **{mean_bs:.4f}** |",
    ]
    _save("surrogate_eval.md", "\n".join(lines) + "\n")
    print("\n" + "\n".join(lines), flush=True)


if __name__ == "__main__":
    main()
