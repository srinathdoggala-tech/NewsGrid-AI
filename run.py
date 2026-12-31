"""Runs everything.

python run.py learn [d1 d2 d3 d4 d5]     5 rounds of autonomous learning, one day's news each
python run.py final [d1 d2 d3]           the learned creator on unseen days, compared with strategy-0
python run.py all                        learn + final in one command on default disjoint chronological days

Both save after every round, so running the same command again carries on after a crash.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import charts
import creator
import gemini
import metrics
import news
from check_puzzle import LIMIT, check
from creator import create
from label import load_day
from learner import brier_score, expected_mix_cost, observe, off_target, propose, scores, solve_rates
from player import play_all, read_news

OUT = Path(__file__).with_name("results")
LEARNING_DAYS = ["2026-12-23", "2026-12-24", "2026-12-25", "2026-12-26", "2026-12-27"]
FINAL_DAYS = ["2026-12-28", "2026-12-29", "2026-12-30"]
REPEATS = 3  # plays per puzzle when comparing, because one play can be lucky


def save(name, data):
    OUT.mkdir(exist_ok=True)
    (OUT / name).write_text(data if isinstance(data, str) else json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def make_and_play(articles, memory, strategy, puzzle_id):
    puzzle, kinds = create(articles, strategy, puzzle_id)
    puzzle["plays"] = play_all(puzzle, memory)
    errors = check(puzzle)
    if errors:
        raise SystemExit(f"{puzzle_id} breaks dubdub's rules: {errors}")
    print(f"{puzzle_id}: {scores(puzzle['plays'])}, {off_target(puzzle['plays'])} off target", flush=True)
    return puzzle, kinds


def table(plays):
    return "| Persona | Solved | Gave up |\n|---|---|---|\n" + "\n".join(
        f"| {p['persona']} | {p['words_solved']} of 8 | {'yes' if p['gave_up'] else 'no'} |" for p in plays)


def _save_run_config(learning_days, final_days=None):
    cfg = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "model": gemini.get_model(),
        "thinking_level": gemini.get_thinking_level(),
        "news_provider": news.active_provider(),
        "learning_days": learning_days,
        "final_days": final_days or [],
        "repeats_per_final_puzzle": REPEATS,
        "gemini_usage": gemini.used,
    }
    save("run_config.json", cfg)


def learn(days):
    """Play, work out what to change, try the change on a practice puzzle, and keep it if strictly better (or better expected calibration on ties)."""
    initial_strategy = load(Path(__file__).with_name("strategy.json"))
    state = {
        "days": days,
        "done": 0,
        "strategy": initial_strategy,
        "evidence": [],
        "history": [],
        "rounds": [],
        "log": "# Improvement log\n\nWritten by the code. Target: each persona solves 5 or 6 of 8. "
               '"Off target" is how many words the three personas are away from that in total, so 0 is perfect.\n'
               "Each round evaluates on a new day before updating (out-of-sample), then tests proposed changes on a "
               "same-day practice puzzle. True generalization is measured separately on unseen final days.\n",
    }
    if (OUT / "state.json").exists():
        state = load(OUT / "state.json")
        if state["days"] != days:
            raise SystemExit(f"{OUT} holds a run on other days: {state['days']}. Move that folder away to start a new one.")
        print(f"Carrying on after round {state['done']}.")
    save("strategy-0.json", initial_strategy)
    for number in range(state["done"] + 1, len(days) + 1):
        strategy, calls = state["strategy"], gemini.used["calls"]
        day = days[number - 1]
        print(f"[Round {number}/{len(days)}] Loading news for {day}...", flush=True)
        articles = load_day(day)
        print(f"[Round {number}/{len(days)}] {len(articles)} articles ready; personas reading...", flush=True)
        memory = read_news(articles)
        prior_rates = solve_rates(state["evidence"], strategy["mix"])
        puzzle, kinds = make_and_play(articles, memory, strategy, f"round-{number}")
        round_creator_stats = dict(creator.LAST_STATS)
        save(f"round-{number}.json", puzzle)
        obs = observe(puzzle, kinds)
        round_brier = brier_score(obs, prior_rates)
        before = off_target(puzzle["plays"])
        state["evidence"].append(obs)
        for rule in strategy["rules"]:
            rule["results"].append(before)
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
                practice, practice_kinds = make_and_play(articles, memory, new, f"practice-{number}")
                save(f"practice-{number}.json", practice)
                after = off_target(practice["plays"])
                state["evidence"].append(observe(practice, practice_kinds))
                for rule in new["rules"]:
                    rule["results"].append(after)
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
        state.setdefault("rounds", []).append(round_record)
        entry += [f"**Result:** {summary} The next round uses strategy {state['strategy']['version']}. "
                  f"({gemini.used['calls'] - calls} Gemini calls)\n"]
        state["log"] += "\n".join(entry)
        state["done"] = number
        save(f"strategy-after-round-{number}.json", state["strategy"])
        save("improvement_log.md", state["log"])
        save("learning_memory.json", {
            "days": days,
            "current_strategy": state["strategy"],
            "solve_rates": {f"{p}|{k}": round(v, 4) for (p, k), v in solve_rates(state["evidence"], state["strategy"]["mix"]).items()},
            "rounds": state["rounds"],
            "history": state["history"],
        })
        save("state.json", state)  # last, so a crash before this repeats the round
        _save_run_config(days)
        charts.draw(OUT)
        print(f"Round {number}: {summary}", flush=True)


def final(days):
    """One puzzle per unseen day, played once and saved. Then first and learned strategies are compared fairly."""
    state = load(OUT / "state.json") if (OUT / "state.json").exists() else {"done": 0, "days": LEARNING_DAYS}
    if state["done"] < len(state["days"]):
        raise SystemExit("Finish `python run.py learn` first.")
    if set(days) & set(state["days"]):
        raise SystemExit("The final days must be ones it hasn't learned from.")
    first = load(OUT / "strategy-0.json")
    results, final_metrics, baseline_metrics = [], [], []
    for number, day in enumerate(days, 1):
        path = OUT / f"compare-{number}.json"
        if not path.exists() or load(path)["day"] != day:
            print(f"[Final {number}/{len(days)}] Loading news for {day}...", flush=True)
            articles = load_day(day)
            print(f"[Final {number}/{len(days)}] {len(articles)} articles ready; personas reading...", flush=True)
            memory = read_news(articles)
            puzzle, _ = make_and_play(articles, memory, state["strategy"], f"final-{number}")
            learned_stats = dict(creator.LAST_STATS)
            save(f"final-{number}.json", puzzle)
            baseline, _ = make_and_play(articles, memory, first, f"baseline-{number}")
            base_stats = dict(creator.LAST_STATS)
            save(f"baseline-{number}.json", baseline)
            plays = {name: [p["plays"]] + [play_all(p, memory) for _ in range(REPEATS - 1)]
                     for name, p in (("first", baseline), ("learned", puzzle))}
            save(path.name, {
                "day": day,
                **{name: [scores(p) for p in runs] for name, runs in plays.items()},
                "metrics": {
                    "learned": metrics.puzzle_metrics(puzzle, learned_stats),
                    "first": metrics.puzzle_metrics(baseline, base_stats),
                },
            })
        comp = load(path)
        results.append(comp)
        if "metrics" in comp:
            final_metrics.append(comp["metrics"]["learned"])
            baseline_metrics.append(comp["metrics"]["first"])
    lines = ["# First strategy against learned strategy\n", f"Same unseen days, {REPEATS} plays of each puzzle. Written by the code.\n",
             "| Strategy | Persona | Solved, by day | Average | Plays on 5-6 |", "|---|---|---|---|---|"]
    for name in ("first", "learned"):
        for persona in LIMIT:
            by_day = [[s[persona] for s in r[name]] for r in results]
            flat = sum(by_day, [])
            lines.append(f"| {name} | {persona} | {' / '.join(', '.join(map(str, d)) for d in by_day)} | {sum(flat) / len(flat):.1f} "
                         f"| {sum(5 <= s <= 6 for s in flat)} of {len(flat)} |")
    comp_summary = metrics.summarize_comparison(results)
    lines += [
        "",
        "## Summary",
        f"- First strategy: mean off-target/puzzle = **{comp_summary['first']['mean_off_target_per_puzzle']:.2f}**, "
        f"on-target rate = **{comp_summary['first']['target_hit_rate']:.0%}** "
        f"({comp_summary['first']['total_target_hits']}/{comp_summary['first']['total_persona_plays']})",
        f"- Learned strategy: mean off-target/puzzle = **{comp_summary['learned']['mean_off_target_per_puzzle']:.2f}**, "
        f"on-target rate = **{comp_summary['learned']['target_hit_rate']:.0%}** "
        f"({comp_summary['learned']['total_target_hits']}/{comp_summary['learned']['total_persona_plays']})",
        f"- Delta (learned - first): off-target/puzzle = **{comp_summary['delta']['off_target_per_puzzle']:+.2f}**, "
        f"on-target rate = **{comp_summary['delta']['target_hit_rate']:+.0%}**",
    ]
    save("comparison.md", "\n".join(lines) + "\n")
    save("metrics.json", {
        "learning_rounds": state.get("rounds", []),
        "final_comparison": comp_summary,
        "final_puzzles": final_metrics,
        "baseline_puzzles": baseline_metrics,
        "gemini_usage": gemini.used,
    })
    _save_run_config(state["days"], days)
    charts.draw(OUT)
    print("\n".join(lines))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    command, days = (sys.argv[1:2] or [""])[0], sys.argv[2:]
    if command == "learn":
        learn(days or LEARNING_DAYS)
    elif command == "final":
        final(days or FINAL_DAYS)
    elif command == "all":
        learn(LEARNING_DAYS)
        final(FINAL_DAYS)
    else:
        raise SystemExit(__doc__)
    print("Gemini used:", gemini.used)
