"""Runs everything.

python run.py learn [d1 d2 d3 d4 d5]     5 rounds of autonomous learning, one day's news each
python run.py final [d1 d2 d3]           the learned creator on unseen days, compared with strategy-0
python run.py ablate [d1 d2 d3]          4-arm ablation: first vs mix_only vs rules_only vs learned
python run.py all                        learn + final + ablate in one command on default disjoint days

All commands checkpoint after every round/day, so re-running carries on cleanly after an interruption.
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import charts
import charts_hallmark
import creator
import gemini
import metrics
import news
import surrogate
from check_puzzle import LIMIT, check
from creator import create
from label import load_day
from learner import (
    brier_score,
    expected_mix_cost,
    observe,
    off_target,
    propose,
    scores,
    sensitivity_analysis,
    solve_rates,
)
from player import play_all, player_fingerprint, read_news

OUT = Path(__file__).with_name("results")
REPEATS = 3


def default_days(today=None):
    """Return 5 rolling learning days and 3 disjoint final days ending yesterday (in NEWS_TIMEZONE)."""
    if today is None:
        tz = news.get_target_timezone()
        today = datetime.now(tz).date()
    from datetime import timedelta
    yesterday = today - timedelta(days=1)
    learning = [(yesterday - timedelta(days=i)).isoformat() for i in range(7, 2, -1)]
    final_d = [(yesterday - timedelta(days=i)).isoformat() for i in range(2, -1, -1)]
    return learning, final_d


LEARNING_DAYS, FINAL_DAYS = default_days()


class Colors:
    RESET, BOLD, DIM = "\033[0m", "\033[1m", "\033[2m"
    FG_RED, FG_GREEN, FG_YELLOW, FG_CYAN, FG_GRAY = "\033[31m", "\033[32m", "\033[33m", "\033[36m", "\033[90m"

    @classmethod
    def enabled(cls):
        return sys.stdout.isatty() and (sys.platform != "win32" or "WT_SESSION" in os.environ or "ANSICON" in os.environ)


def _c(text, color):
    return f"{color}{text}{Colors.RESET}" if Colors.enabled() else text


def save(name, data):
    OUT.mkdir(exist_ok=True)
    (OUT / name).write_text(data if isinstance(data, str) else json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _scores_off_target(score_dict):
    return sum(max(5 - s, s - 6, 0) for s in score_dict.values())


def _save_run_config(learning_days, final_days=None):
    cfg = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "model": gemini.get_model(),
        "review_model": gemini.get_review_model(),
        "thinking_level": gemini.get_thinking_level(),
        "temperature": gemini.get_temperature(),
        "news_provider": news.active_provider(),
        "news_timezone": "IST" if news.get_target_timezone() == news.IST else "UTC",
        "learning_days": learning_days,
        "final_days": final_days or [],
        "repeats_per_final_puzzle": REPEATS,
        "player_sha256": player_fingerprint(),
        "llm_cache_mode": gemini.get_cache_mode(),
        "gemini_usage": gemini.used,
    }
    save("run_config.json", cfg)


def make_and_play(articles, memory, strategy, puzzle_id, avoid_answers=None):
    prev = set(creator.AVOID_ANSWERS)
    if avoid_answers is not None:
        creator.AVOID_ANSWERS.clear()
        creator.AVOID_ANSWERS.update(a.upper() for a in avoid_answers)
    try:
        puzzle, kinds = create(articles, strategy, puzzle_id)
    finally:
        creator.AVOID_ANSWERS.clear()
        creator.AVOID_ANSWERS.update(prev)
    puzzle["plays"] = play_all(puzzle, memory)
    errors = check(puzzle)
    if errors:
        raise SystemExit(f"{puzzle_id} breaks dubdub's rules: {errors}")
    ot = off_target(puzzle["plays"])
    color = Colors.FG_GREEN if ot == 0 else (Colors.FG_YELLOW if ot <= 2 else Colors.FG_RED)
    print(f"  {puzzle_id}: {scores(puzzle['plays'])} | {_c(f'{ot} off target', color)}", flush=True)
    return puzzle, kinds


def table(plays):
    return "| Persona | Solved | Gave up |\n|---|---|---|\n" + "\n".join(
        f"| {p['persona']} | {p['words_solved']} of 8 | {'yes' if p['gave_up'] else 'no'} |" for p in plays)


def _tag_rule_result(rules, puzzle_id, stage, ot_value):
    for rule in rules:
        rule["results"].append(ot_value)
        rule.setdefault("result_details", []).append({"puzzle_id": puzzle_id, "stage": stage, "off_target": ot_value})


def _refresh_visuals():
    charts.draw(OUT)
    try:
        charts_hallmark.draw_extras(OUT)
    except Exception as exc:
        print(f"Warning: could not draw extra SVGs ({type(exc).__name__}: {exc})", file=sys.stderr, flush=True)


def learn(days):
    """Play, work out what to change, try the change on a practice puzzle, and keep it if strictly better (or lower expected cost on ties)."""
    initial_strategy = load(Path(__file__).with_name("strategy.json"))
    state = {
        "days": days,
        "done": 0,
        "strategy": initial_strategy,
        "evidence": [],
        "history": [],
        "rounds": [],
        "used_answers": [],
        "log": "# Improvement log\n\nWritten by the code. Target: each persona solves 5 or 6 of 8. "
               '"Off target" is how many words the three personas are away from that in total, so 0 is perfect.\n'
               "Each round evaluates on a new day before updating (out-of-sample), then tests proposed changes on a "
               "same-day practice puzzle. True generalization is measured separately on unseen final days.\n",
    }
    cur_fp = player_fingerprint()
    if (OUT / "state.json").exists():
        state = load(OUT / "state.json")
        if state["days"] != days:
            raise SystemExit(f"{OUT} holds a run on other days: {state['days']}. Move that folder away to start a new one.")
        saved_fp = state.get("player_sha256")
        if saved_fp and saved_fp != cur_fp:
            raise SystemExit(f"Frozen player drift detected! Saved SHA-256 {saved_fp[:12]} != current {cur_fp[:12]}.")
        print(f"Carrying on after round {state['done']}.", flush=True)
    state["player_sha256"] = cur_fp
    save("strategy-0.json", initial_strategy)

    for number in range(state["done"] + 1, len(days) + 1):
        strategy, calls = state["strategy"], gemini.used["calls"]
        day = days[number - 1]
        print(f"\n[Round {number}/{len(days)}] Loading news for {day}...", flush=True)
        articles = load_day(day)
        print(f"[Round {number}/{len(days)}] {len(articles)} articles ready; personas reading...", flush=True)
        memory = read_news(articles)
        prior_rates = solve_rates(state["evidence"], strategy["mix"])
        used_set = set(state.get("used_answers", []))
        puzzle, kinds = make_and_play(articles, memory, strategy, f"round-{number}", avoid_answers=used_set)
        round_creator_stats = dict(creator.LAST_STATS)
        save(f"round-{number}.json", puzzle)
        obs = observe(puzzle, kinds)
        round_brier = brier_score(obs, prior_rates)
        before = off_target(puzzle["plays"])
        state["evidence"].append(obs)
        state.setdefault("used_answers", []).extend(
            w["answer"] for w in puzzle["words"] if w["answer"] not in state.get("used_answers", [])
        )
        _tag_rule_result(strategy["rules"], f"round-{number}", "round", before)
        entry = [f"\n## Round {number}: {day}\n", table(puzzle["plays"]),
                 f"\nMade with strategy {strategy['version']} (mix: `{strategy['mix']}`). Off target: **{before}**"
                 + (f". Pre-round solve-rate Brier score: **{round_brier:.3f}**.\n" if round_brier is not None else ".\n")]
        round_record = {
            "round": number,
            "day": day,
            "strategy_version_before": strategy["version"],
            "scores_before": scores(puzzle["plays"]),
            "off_target_before": before,
            "pre_round_brier": round(round_brier, 4) if round_brier is not None else None,
            "metrics": metrics.puzzle_metrics(puzzle, round_creator_stats),
            "diagnosis": "",
            "changes": [],
            "practice_scores": None,
            "practice_off_target": None,
            "kept": None,
        }
        if before == 0:
            summary = "On target, so nothing was changed."
        else:
            new, notes, diagnosis = propose(strategy, puzzle, kinds, state["evidence"], state["history"])
            round_record["diagnosis"] = diagnosis
            round_record["changes"] = notes
            entry += [f"**What went wrong:** {diagnosis}\n"]
            if notes:
                expected_before = expected_mix_cost(strategy["mix"], solve_rates(state["evidence"], strategy["mix"]))
                expected_after = expected_mix_cost(new["mix"], solve_rates(state["evidence"], new["mix"]))
                practice, practice_kinds = make_and_play(articles, memory, new, f"practice-{number}", avoid_answers=used_set)
                save(f"practice-{number}.json", practice)
                after = off_target(practice["plays"])
                state["evidence"].append(observe(practice, practice_kinds))
                _tag_rule_result(new["rules"], f"practice-{number}", "practice", after)
                kept = after < before or (after == before and expected_after <= expected_before)
                round_record["practice_scores"] = scores(practice["plays"])
                round_record["practice_off_target"] = after
                round_record["expected_off_target_before"] = round(expected_before, 4)
                round_record["expected_off_target_after"] = round(expected_after, 4)
                round_record["kept"] = kept
                entry += ["**Changes tried:**\n", *[f"- {n}" for n in notes],
                          f"\n**Practice puzzle, same news:** {scores(practice['plays'])}, {after} off target "
                          f"(expected off-target {expected_before:.2f} -> {expected_after:.2f}).\n"]
                summary = f"{'Kept' if kept else 'Undone'}: the practice puzzle was {after} off target, against {before} before."
                state["history"].append(f"Round {number}: {'; '.join(notes)}. {summary}")
                if kept:
                    state["strategy"] = new
            else:
                summary = "No change was worth trying."
        round_record["strategy_version_after"] = state["strategy"]["version"]
        round_record["gemini_calls_round"] = gemini.used["calls"] - calls
        round_record["player_sha256"] = cur_fp
        # Fit 9-feature Bayesian logistic regression surrogate on all observed (censored) puzzle rows
        sx, sy = surrogate.puzzle_observations(puzzle)
        state.setdefault("surrogate_X", []).extend(sx)
        state.setdefault("surrogate_y", []).extend(sy)
        s_model = surrogate.fit_map(state["surrogate_X"], state["surrogate_y"])
        state["surrogate"] = {
            "feature_names": list(surrogate.FEATURE_NAMES),
            "w_map": [round(v, 4) for v in s_model["w_map"]],
            "n_obs": s_model["n_obs"],
        }
        state.setdefault("rounds", []).append(round_record)
        entry += [f"**Result:** {summary} The next round uses strategy {state['strategy']['version']}. "
                  f"({gemini.used['calls'] - calls} Gemini calls)\n"]
        state["log"] += "\n".join(entry)
        state["done"] = number
        save(f"strategy-after-round-{number}.json", state["strategy"])
        save("improvement_log.md", state["log"])
        save("learning_memory.json", {
            "days": days,
            "player_sha256": cur_fp,
            "current_strategy": state["strategy"],
            "surrogate": state.get("surrogate"),
            "solve_rates": {f"{p}|{k}": round(v, 4) for (p, k), v in solve_rates(state["evidence"], state["strategy"]["mix"]).items()},
            "rounds": state["rounds"],
            "history": state["history"],
            "sensitivity": sensitivity_analysis(state["evidence"], initial_strategy["mix"]),
        })
        save("state.json", state)
        _save_run_config(days)
        _refresh_visuals()
        print(f"Round {number}: {summary}", flush=True)

    save("sensitivity.json", sensitivity_analysis(state["evidence"], initial_strategy["mix"]))


def final(days):
    """One puzzle per unseen day, played once and saved. Then first and learned strategies are compared fairly."""
    state = load(OUT / "state.json") if (OUT / "state.json").exists() else {"done": 0, "days": LEARNING_DAYS}
    if state["done"] < len(state["days"]):
        raise SystemExit("Finish `python run.py learn` first.")
    if set(days) & set(state["days"]):
        raise SystemExit("The final days must be ones it hasn't learned from.")
    first = load(OUT / "strategy-0.json")
    learned_version = state["strategy"]["version"]
    results, final_metrics, baseline_metrics = [], [], []
    final_puzzles, baseline_puzzles = [], []
    # Seed avoidance with learning-round answers so final/baseline puzzles stay disjoint from training rounds.
    learned_used = set(state.get("used_answers", []))
    base_used = set(state.get("used_answers", []))

    for number, day in enumerate(days, 1):
        path = OUT / f"compare-{number}.json"
        cached = load(path) if path.exists() else None
        if not cached or cached.get("day") != day or cached.get("learned_version", learned_version) != learned_version:
            print(f"\n[Final {number}/{len(days)}] Loading news for {day}...", flush=True)
            articles = load_day(day)
            print(f"[Final {number}/{len(days)}] {len(articles)} articles ready; personas reading...", flush=True)
            memory = read_news(articles)
            puzzle, _ = make_and_play(articles, memory, state["strategy"], f"final-{number}", avoid_answers=learned_used)
            learned_stats = dict(creator.LAST_STATS)
            save(f"final-{number}.json", puzzle)
            baseline, _ = make_and_play(articles, memory, first, f"baseline-{number}", avoid_answers=base_used)
            base_stats = dict(creator.LAST_STATS)
            save(f"baseline-{number}.json", baseline)
            plays = {name: [p["plays"]] + [play_all(p, memory) for _ in range(REPEATS - 1)]
                     for name, p in (("first", baseline), ("learned", puzzle))}
            save(path.name, {
                "day": day,
                "learned_version": learned_version,
                **{name: [scores(p) for p in runs] for name, runs in plays.items()},
                "metrics": {
                    "learned": metrics.puzzle_metrics(puzzle, learned_stats),
                    "first": metrics.puzzle_metrics(baseline, base_stats),
                },
            })
        comp = load(path)
        results.append(comp)
        if (OUT / f"final-{number}.json").exists():
            fp = load(OUT / f"final-{number}.json")
            final_puzzles.append(fp)
            learned_used.update(w["answer"] for w in fp["words"])
        if (OUT / f"baseline-{number}.json").exists():
            bp = load(OUT / f"baseline-{number}.json")
            baseline_puzzles.append(bp)
            base_used.update(w["answer"] for w in bp["words"])
        if "metrics" in comp:
            final_metrics.append(comp["metrics"]["learned"])
            baseline_metrics.append(comp["metrics"]["first"])

    comp_summary = metrics.summarize_comparison(results)
    sig = comp_summary["delta"]["significance"]
    day_level = comp_summary["day_level"]
    repeats_final = metrics.cross_day_repeats(final_puzzles)
    repeats_base = metrics.cross_day_repeats(baseline_puzzles)
    lines = [
        "# First strategy against learned strategy\n",
        f"Same unseen days, {REPEATS} plays of each puzzle. Written by the code.\n",
        "| Strategy | Persona | Solved, by day | Average | Plays on 5-6 |",
        "|---|---|---|---|---|",
    ]
    for name in ("first", "learned"):
        for persona in LIMIT:
            by_day = [[s[persona] for s in r[name]] for r in results]
            flat = sum(by_day, [])
            lines.append(f"| {name} | {persona} | {' / '.join(', '.join(map(str, d)) for d in by_day)} | {sum(flat) / len(flat):.1f} "
                         f"| {sum(5 <= s <= 6 for s in flat)} of {len(flat)} |")
    lines += [
        "",
        "## Summary",
        f"- First strategy: mean off-target/puzzle = **{comp_summary['first']['mean_off_target_per_puzzle']:.2f}**, "
        f"on-target rate = **{comp_summary['first']['target_hit_rate']:.0%}** "
        f"({comp_summary['first']['total_target_hits']}/{comp_summary['first']['total_persona_plays']})",
        f"- Learned strategy: mean off-target/puzzle = **{comp_summary['learned']['mean_off_target_per_puzzle']:.2f}**, "
        f"on-target rate = **{comp_summary['learned']['target_hit_rate']:.0%}** "
        f"({comp_summary['learned']['total_target_hits']}/{comp_summary['learned']['total_persona_plays']})",
        f"- Delta (learned - first): off-target/puzzle = **{comp_summary['delta']['off_target_per_puzzle']:+.2f}** "
        f"(95% paired bootstrap CI: `[{sig['ci95_low']:+.2f}, {sig['ci95_high']:+.2f}]`, "
        f"sign-flip p = **{sig['permutation_p']:.4f}**, n = {sig['n_pairs']} replay pairs across {day_level['n_days']} days), "
        f"on-target rate = **{comp_summary['delta']['target_hit_rate']:+.0%}**",
        f"- Day-level mean off-target (`n = {day_level['n_days']}` distinct puzzles): "
        + "; ".join(f"{d['day']}: {d['first_mean']:.2f} vs {d['learned_mean']:.2f} ({d['diff']:+.2f})" for d in day_level["by_day"]),
        f"- Cross-day repeated answers in final puzzles: **{len(repeats_final)}**"
        + (f" ({repeats_final})" if repeats_final else ""),
        "",
        "## First Play Each Day",
        *[
            f"- {r['day']}: first **{_scores_off_target(r['first'][0])}** vs learned **{_scores_off_target(r['learned'][0])}**"
            for r in results
        ],
    ]
    save("comparison.md", "\n".join(lines) + "\n")
    sens = sensitivity_analysis(state.get("evidence", []), first["mix"])
    save("sensitivity.json", sens)
    save("metrics.json", {
        "learning_rounds": state.get("rounds", []),
        "final_comparison": comp_summary,
        "final_puzzles": final_metrics,
        "baseline_puzzles": baseline_metrics,
        "cross_day_repeats": {"learned": repeats_final, "first": repeats_base},
        "sensitivity": sens,
        "surrogate": state.get("surrogate"),
        "player_sha256": player_fingerprint(),
        "gemini_usage": gemini.used,
    })
    _save_run_config(state["days"], days)
    _refresh_visuals()
    print("\n".join(lines), flush=True)


def ablate(days):
    """4-arm ablation on the same unseen days: first vs mix_only vs rules_only vs learned."""
    state = load(OUT / "state.json") if (OUT / "state.json").exists() else None
    if not state or state["done"] < len(state["days"]):
        raise SystemExit("Finish `python run.py learn` first.")
    first = load(OUT / "strategy-0.json")
    learned = state["strategy"]
    mix_only = {"version": learned["version"], "mix": learned["mix"], "rules": []}
    rules_only = {"version": learned["version"], "mix": first["mix"], "rules": learned["rules"]}
    arms = {"mix_only": mix_only, "rules_only": rules_only}
    arm_used = {name: set(state.get("used_answers", [])) for name in arms}
    out_rows = []
    for number, day in enumerate(days, 1):
        comp_path = OUT / f"compare-{number}.json"
        if not comp_path.exists():
            raise SystemExit(f"Run `python run.py final` first (missing {comp_path.name}).")
        comp = load(comp_path)
        ab_path = OUT / f"ablate-{number}.json"
        if not ab_path.exists() or load(ab_path).get("day") != day:
            print(f"\n[Ablate {number}/{len(days)}] Loading news for {day}...", flush=True)
            articles = load_day(day)
            memory = read_news(articles)
            row = {"day": day, "first": comp["first"], "learned": comp["learned"]}
            for arm_name, strat in arms.items():
                puz, _ = make_and_play(articles, memory, strat, f"{arm_name}-{number}", avoid_answers=arm_used[arm_name])
                arm_used[arm_name].update(w["answer"] for w in puz["words"])
                save(f"{arm_name}-{number}.json", puz)
                runs = [puz["plays"]] + [play_all(puz, memory) for _ in range(REPEATS - 1)]
                row[arm_name] = [scores(p) for p in runs]
            save(ab_path.name, row)
        else:
            for arm_name in arms:
                ap = OUT / f"{arm_name}-{number}.json"
                if ap.exists():
                    arm_used[arm_name].update(w["answer"] for w in load(ap)["words"])
        out_rows.append(load(ab_path))

    def arm_stats(name):
        offs = [_scores_off_target(run) for r in out_rows for run in r[name]]
        vals = [run[p] for r in out_rows for run in r[name] for p in LIMIT]
        hits = sum(5 <= v <= 6 for v in vals)
        return {
            "mean_off_target": round(sum(offs) / len(offs), 3),
            "target_hits": hits,
            "total": len(vals),
            "target_hit_rate": round(hits / len(vals), 3),
            "mean_solved": round(sum(vals) / len(vals), 3),
        }

    summary = {name: arm_stats(name) for name in ("first", "mix_only", "rules_only", "learned")}
    lines = [
        "# Ablation Study (Unseen Days)\n",
        f"Isolates word-mix optimization from clue-rule edits across {len(days)} unseen days ({REPEATS} plays/puzzle).\n",
        "| Arm | Mix | Rules | Mean off-target | On-target rate | Mean solved |",
        "|---|---|---|---:|---:|---:|",
        f"| `first` | v0 (`3H/5A`) | none | **{summary['first']['mean_off_target']:.2f}** | {summary['first']['target_hit_rate']:.0%} ({summary['first']['target_hits']}/{summary['first']['total']}) | {summary['first']['mean_solved']:.2f} |",
        f"| `mix_only` | v{learned['version']} | none | **{summary['mix_only']['mean_off_target']:.2f}** | {summary['mix_only']['target_hit_rate']:.0%} ({summary['mix_only']['target_hits']}/{summary['mix_only']['total']}) | {summary['mix_only']['mean_solved']:.2f} |",
        f"| `rules_only` | v0 (`3H/5A`) | v{learned['version']} | **{summary['rules_only']['mean_off_target']:.2f}** | {summary['rules_only']['target_hit_rate']:.0%} ({summary['rules_only']['target_hits']}/{summary['rules_only']['total']}) | {summary['rules_only']['mean_solved']:.2f} |",
        f"| `learned` | v{learned['version']} | v{learned['version']} | **{summary['learned']['mean_off_target']:.2f}** | {summary['learned']['target_hit_rate']:.0%} ({summary['learned']['target_hits']}/{summary['learned']['total']}) | {summary['learned']['mean_solved']:.2f} |",
    ]
    save("ablation.json", {"days": days, "summary": summary, "by_day": out_rows})
    save("ablation.md", "\n".join(lines) + "\n")
    print("\n".join(lines), flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    command, days = (sys.argv[1:2] or [""])[0], sys.argv[2:]
    if command == "learn":
        learn(days or default_days()[0])
    elif command == "final":
        final(days or default_days()[1])
    elif command == "ablate":
        ablate(days or default_days()[1])
    elif command == "all":
        l_days, f_days = default_days()
        learn(l_days)
        final(f_days)
        ablate(f_days)
    else:
        raise SystemExit(__doc__)
    print("Gemini used:", gemini.used, flush=True)
