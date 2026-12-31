"""Runs everything.

python run.py learn [d1 d2 d3 d4 d5]     5 rounds of autonomous learning, one day's news each
python run.py final [d1 d2 d3]           the learned creator on unseen days, compared with strategy-0
python run.py all                        learn + final in one command on default disjoint chronological days

Both save after every round, so running the same command again carries on after a crash.
"""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import charts
import charts_hallmark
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


# ============================================================
# CLI Output Helpers (Hallmark-inspired)
# ============================================================
class Colors:
    """ANSI color codes for terminal output."""
    RESET = '\033[0m'
    BOLD = '\033[1m'
    DIM = '\033[2m'
    
    # Foreground
    FG_DEFAULT = '\033[39m'
    FG_BLACK = '\033[30m'
    FG_RED = '\033[31m'
    FG_GREEN = '\033[32m'
    FG_YELLOW = '\033[33m'
    FG_BLUE = '\033[34m'
    FG_MAGENTA = '\033[35m'
    FG_CYAN = '\033[36m'
    FG_WHITE = '\033[37m'
    FG_GRAY = '\033[90m'
    
    # Bright foreground
    FG_BRIGHT_RED = '\033[91m'
    FG_BRIGHT_GREEN = '\033[92m'
    FG_BRIGHT_YELLOW = '\033[93m'
    FG_BRIGHT_BLUE = '\033[94m'
    FG_BRIGHT_MAGENTA = '\033[95m'
    FG_BRIGHT_CYAN = '\033[96m'
    FG_BRIGHT_WHITE = '\033[97m'
    
    # Background
    BG_RED = '\033[41m'
    BG_GREEN = '\033[42m'
    BG_YELLOW = '\033[43m'
    BG_BLUE = '\033[44m'

    @classmethod
    def enabled(cls):
        """Check if color output is supported."""
        return sys.stdout.isatty() and sys.platform != 'win32' or 'ANSICON' in os.environ if 'os' in globals() else sys.stdout.isatty()


class Spinner:
    """Simple spinner for long-running operations."""
    FRAMES = ['⠋', '⠙', '⠹', '⠸', '⠼', '⠴', '⠦', '⠧', '⠇', '⠏']
    
    def __init__(self, message='', color=Colors.FG_CYAN):
        self.message = message
        self.color = color
        self.running = False
        self.thread = None
        self._index = 0
    
    def start(self):
        self.running = True
        self._index = 0
        sys.stdout.write(f'\r{self.color}{self.FRAMES[0]}{Colors.RESET} {self.message}')
        sys.stdout.flush()
    
    def update(self, message=None):
        if message is not None:
            self.message = message
        self._index = (self._index + 1) % len(self.FRAMES)
        sys.stdout.write(f'\r{self.color}{self.FRAMES[self._index]}{Colors.RESET} {self.message}')
        sys.stdout.flush()
    
    def stop(self, final_message=None, success=True):
        self.running = False
        icon = f'{Colors.FG_GREEN}✓{Colors.RESET}' if success else f'{Colors.FG_RED}✗{Colors.RESET}'
        msg = final_message or self.message
        sys.stdout.write(f'\r{icon} {msg}\n')
        sys.stdout.flush()


def c(text, color):
    """Colorize text if colors are enabled."""
    if Colors.enabled():
        return f'{color}{text}{Colors.RESET}'
    return text


def bold(text):
    return c(text, Colors.BOLD)


def dim(text):
    return c(text, Colors.DIM)


def green(text):
    return c(text, Colors.FG_GREEN)


def red(text):
    return c(text, Colors.FG_RED)


def yellow(text):
    return c(text, Colors.FG_YELLOW)


def blue(text):
    return c(text, Colors.FG_BLUE)


def cyan(text):
    return c(text, Colors.FG_CYAN)


def gray(text):
    return c(text, Colors.FG_GRAY)


def print_header(title, subtitle=None):
    """Print a styled header."""
    width = 60
    line = '─' * width
    print(f'\n{cyan(line)}')
    print(f'{bold(title)}')
    if subtitle:
        print(f'{dim(subtitle)}')
    print(f'{cyan(line)}')


def print_section(title):
    """Print a section header."""
    print(f'\n{bold(title)}')
    print(f'{cyan("─" * len(title))}')


def print_kv(key, value, key_color=Colors.FG_CYAN, val_color=Colors.FG_WHITE):
    """Print a key-value pair."""
    print(f'  {c(key, key_color)}: {c(str(value), val_color)}')


def print_metric(label, value, delta=None, unit=''):
    """Print a metric with optional delta."""
    delta_str = ''
    if delta is not None:
        # Handle both numeric and string delta
        try:
            d = float(delta)
            if d > 0:
                delta_str = f' {green(f"+{d}{unit}")}'
            elif d < 0:
                delta_str = f' {red(f"{d}{unit}")}'
            else:
                delta_str = f' {gray(f"±0{unit}")}'
        except (ValueError, TypeError):
            # Already formatted string
            if str(delta).startswith('-'):
                delta_str = f' {red(f"{delta}{unit}")}'
            elif str(delta).startswith('+'):
                delta_str = f' {green(f"{delta}{unit}")}'
            else:
                delta_str = f' {gray(f"{delta}{unit}")}'
    print(f'  {bold(label)}: {cyan(str(value))}{unit}{delta_str}')


def print_table(headers, rows, col_widths=None):
    """Print a formatted table."""
    if not rows:
        print(f'  {dim("(no data)")}')
        return
    
    if col_widths is None:
        col_widths = [max(len(str(h)), max(len(str(r[i])) for r in rows)) + 2 for i, h in enumerate(headers)]
    
    # Header
    header_row = '  ' + ' │ '.join(h.ljust(w) for h, w in zip(headers, col_widths))
    print(c(header_row, Colors.BOLD))
    print(f'  {c("─" * sum(w + 3 for w in col_widths), Colors.FG_GRAY)}')
    
    # Rows
    for row in rows:
        row_str = '  ' + ' │ '.join(str(c).ljust(w) for c, w in zip(row, col_widths))
        print(row_str)


def print_progress_bar(current, total, width=40, prefix='', suffix=''):
    """Print a progress bar."""
    if total == 0:
        return
    pct = current / total
    filled = int(width * pct)
    bar = '█' * filled + '░' * (width - filled)
    color = Colors.FG_GREEN if pct == 1.0 else Colors.FG_CYAN
    sys.stdout.write(f'\r  {prefix} {c(bar, color)} {pct*100:.0f}% {suffix}')
    sys.stdout.flush()
    if current == total:
        print()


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
    
    # Pretty print result
    score_str = ', '.join(f"{p['persona']}: {p['words_solved']}/8" for p in puzzle['plays'])
    ot = off_target(puzzle['plays'])
    ot_color = Colors.FG_GREEN if ot == 0 else (Colors.FG_YELLOW if ot <= 2 else Colors.FG_RED)
    print(f"  {puzzle_id}: {score_str} | {c(f'{ot} off target', ot_color)}")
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
    """Play, work out what to change, try the change on a practice puzzle, and keep it if strictly better."""
    print_header('NewsGrid AI — Learning Loop', f'{len(days)} rounds on chronological days')
    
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
        print(f"  {cyan('Resuming')} after round {state['done']}.")
    save("strategy-0.json", initial_strategy)

    for number in range(state["done"] + 1, len(days) + 1):
        print_section(f'Round {number} / {len(days)}')
        strategy, calls = state["strategy"], gemini.used["calls"]
        day = days[number - 1]
        
        # Loading news
        spinner = Spinner(f'Loading news for {day}...')
        spinner.start()
        articles = load_day(day)
        spinner.stop(f'Loaded {len(articles)} articles for {day}')
        
        # Personas reading
        spinner = Spinner('Personas reading articles...')
        spinner.start()
        memory = read_news(articles)
        spinner.stop('Personas finished reading')
        
        prior_rates = solve_rates(state["evidence"], strategy["mix"])
        
        # Create & play puzzle
        spinner = Spinner(f'Creating puzzle round-{number}...')
        spinner.start()
        puzzle, kinds = make_and_play(articles, memory, strategy, f"round-{number}")
        spinner.stop(f'Puzzle round-{number} complete')
        
        round_creator_stats = dict(creator.LAST_STATS)
        save(f"round-{number}.json", puzzle)
        obs = observe(puzzle, kinds)
        round_brier = brier_score(obs, prior_rates)
        before = off_target(puzzle["plays"])
        state["evidence"].append(obs)
        for rule in strategy["rules"]:
            rule["results"].append(before)
        
        # Print round summary
        print()
        print_table(
            ['Persona', 'Solved', 'Gave up'],
            [[p['persona'].replace('_', ' ').title(), f"{p['words_solved']}/8", 'Yes' if p['gave_up'] else 'No'] for p in puzzle['plays']]
        )
        print()
        
        ot_color = Colors.FG_GREEN if before == 0 else (Colors.FG_YELLOW if before <= 2 else Colors.FG_RED)
        print_kv('Strategy', f"{strategy['version']} (mix: `{strategy['mix']}`)")
        print_kv('Off-target', f"{before}", val_color=ot_color)
        if round_brier is not None:
            print_kv('Pre-round Brier', f"{round_brier:.3f}")
        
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
            print(f"  {green('✓')} {summary}")
        else:
            print(f"  {yellow('Analyzing')} failures and proposing changes...")
            new, notes, diagnosis = propose(strategy, puzzle, kinds, state["evidence"], state["history"])
            round_record["diagnosis"] = diagnosis
            round_record["changes"] = notes
            entry += [f"**What went wrong:** {diagnosis}\n"]
            
            if notes:
                print_kv('Diagnosis', diagnosis)
                print_kv('Proposed changes', f"{len(notes)} edit(s)")
                for n in notes:
                    print(f'    {cyan("→")} {n}')
                
                expected_before = expected_mix_cost(strategy["mix"], solve_rates(state["evidence"], strategy["mix"]))
                expected_after = expected_mix_cost(new["mix"], solve_rates(state["evidence"], new["mix"]))
                
                print(f"  {cyan('Validating')} on practice puzzle...")
                spinner = Spinner('Running practice puzzle...')
                spinner.start()
                practice, practice_kinds = make_and_play(articles, memory, new, f"practice-{number}")
                spinner.stop('Practice puzzle complete')
                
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
                
                if kept:
                    summary = f"Kept: the practice puzzle was {after} off target, against {before} before."
                    print(f"  {green('✓ Kept')}: {after} off target (was {before})")
                else:
                    summary = f"Undone: the practice puzzle was {after} off target, against {before} before."
                    print(f"  {red('✗ Undone')}: {after} off target (was {before})")
                
                print_kv('Expected off-target', f"{expected_before:.2f} → {expected_after:.2f}")
                state["history"].append(f"Round {number}: {'; '.join(notes)}. {summary}")
                if kept:
                    state["strategy"] = new
            else:
                summary = "No change was worth trying."
                print(f"  {dim(summary)}")
        
        round_record["strategy_version_after"] = state["strategy"]["version"]
        round_record["gemini_calls_round"] = gemini.used["calls"] - calls
        state.setdefault("rounds", []).append(round_record)
        entry += [f"**Result:** {summary} The next round uses strategy {state['strategy']['version']}. "
                  f"({gemini.used['calls'] - calls} Gemini calls)\n"]
        state["log"] += "\n".join(entry)
        state["done"] = number
        
        # Save checkpoint
        save(f"strategy-after-round-{number}.json", state["strategy"])
        save("improvement_log.md", state["log"])
        save("learning_memory.json", {
            "days": days,
            "current_strategy": state["strategy"],
            "solve_rates": {f"{p}|{k}": round(v, 4) for (p, k), v in solve_rates(state["evidence"], state["strategy"]["mix"]).items()},
            "rounds": state["rounds"],
            "history": state["history"],
        })
        save("state.json", state)
        _save_run_config(days)
        
        # Generate charts (both versions)
        charts.draw(OUT)
        charts_hallmark.draw(OUT)
        
        print(f"  {dim('Charts updated')}")
        print()


def final(days):
    """One puzzle per unseen day, played once and saved. Then first and learned strategies are compared fairly."""
    print_header('NewsGrid AI — Final Evaluation', f'{len(days)} unseen days, {REPEATS} repeats each')
    
    state = load(OUT / "state.json") if (OUT / "state.json").exists() else {"done": 0, "days": LEARNING_DAYS}
    if state["done"] < len(state["days"]):
        raise SystemExit("Finish `python run.py learn` first.")
    if set(days) & set(state["days"]):
        raise SystemExit("The final days must be ones it hasn't learned from.")
    
    first = load(OUT / "strategy-0.json")
    results, final_metrics, baseline_metrics = [], [], []
    
    for number, day in enumerate(days, 1):
        print_section(f'Final {number} / {len(days)} — {day}')
        path = OUT / f"compare-{number}.json"
        
        if not path.exists() or load(path)["day"] != day:
            spinner = Spinner(f'Loading news for {day}...')
            spinner.start()
            articles = load_day(day)
            spinner.stop(f'{len(articles)} articles loaded')
            
            spinner = Spinner('Personas reading...')
            spinner.start()
            memory = read_news(articles)
            spinner.stop('Reading complete')
            
            # Learned strategy
            spinner = Spinner('Running learned strategy...')
            spinner.start()
            puzzle, _ = make_and_play(articles, memory, state["strategy"], f"final-{number}")
            spinner.stop(f'Final-{number} (learned) complete')
            learned_stats = dict(creator.LAST_STATS)
            save(f"final-{number}.json", puzzle)
            
            # Baseline strategy
            spinner = Spinner('Running baseline strategy...')
            spinner.start()
            baseline, _ = make_and_play(articles, memory, first, f"baseline-{number}")
            spinner.stop(f'Baseline-{number} (first) complete')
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
        else:
            print(f"  {dim('Already computed, loading from cache')}")
            if (OUT / f"final-{number}.json").exists():
                pass  # answers already tracked
        
        comp = load(path)
        results.append(comp)
        if "metrics" in comp:
            final_metrics.append(comp["metrics"]["learned"])
            baseline_metrics.append(comp["metrics"]["first"])
    
    # Print comparison table
    print_section('Results Summary')
    
    # Aggregate scores
    for name in ("first", "learned"):
        label = "Baseline (v0)" if name == "first" else "Learned (v4)"
        color = Colors.FG_RED if name == "first" else Colors.FG_GREEN
        print(f'\n  {c(label, color)}:')
        for persona in LIMIT:
            by_day = [[s[persona] for s in r[name]] for r in results]
            flat = sum(by_day, [])
            avg = sum(flat) / len(flat)
            on_target = sum(5 <= s <= 6 for s in flat)
            pname = persona.replace('_', ' ').title()
            print(f'    {pname}: {avg:.1f} avg | {on_target}/{len(flat)} on target | by day: {", ".join(", ".join(map(str, d)) for d in by_day)}')
    
    comp_summary = metrics.summarize_comparison(results)
    
    print_section('Aggregate Metrics')
    print_metric('First strategy — Mean off-target/puzzle', f"{comp_summary['first']['mean_off_target_per_puzzle']:.2f}")
    print_metric('First strategy — On-target rate', f"{comp_summary['first']['target_hit_rate']:.0%}",
                 f"({comp_summary['first']['total_target_hits']}/{comp_summary['first']['total_persona_plays']})")
    print_metric('Learned strategy — Mean off-target/puzzle', f"{comp_summary['learned']['mean_off_target_per_puzzle']:.2f}")
    print_metric('Learned strategy — On-target rate', f"{comp_summary['learned']['target_hit_rate']:.0%}",
                 f"({comp_summary['learned']['total_target_hits']}/{comp_summary['learned']['total_persona_plays']})")
    print_metric('Delta (learned - first) — Off-target/puzzle', f"{comp_summary['delta']['off_target_per_puzzle']:+.2f}")
    print_metric('Delta (learned - first) — On-target rate', f"{comp_summary['delta']['target_hit_rate']:+.0%}")
    
    # First-play results
    print_section('First Play Each Day (Learned vs Baseline)')
    for number, day in enumerate(days, 1):
        comp = load(OUT / f"compare-{number}.json")
        first_ot = off_target(comp['first'][0])
        learned_ot = off_target(comp['learned'][0])
        winner = 'learned' if learned_ot < first_ot else ('first' if first_ot < learned_ot else 'tie')
        w_color = Colors.FG_GREEN if winner == 'learned' else (Colors.FG_RED if winner == 'first' else Colors.FG_YELLOW)
        print(f'  {day}: Baseline {first_ot} | Learned {learned_ot} → {c(winner.upper(), w_color)}')
    
    # Save outputs
    lines = ["# First strategy against learned strategy\n",
             f"Same unseen days, {REPEATS} plays of each puzzle. Written by the code.\n",
             "| Strategy | Persona | Solved, by day | Average | Plays on 5-6 |", "|---|---|---|---|---|"]
    for name in ("first", "learned"):
        for persona in LIMIT:
            by_day = [[s[persona] for s in r[name]] for r in results]
            flat = sum(by_day, [])
            lines.append(f"| {name} | {persona} | {' / '.join(', '.join(map(str, d)) for d in by_day)} | {sum(flat) / len(flat):.1f} "
                         f"| {sum(5 <= s <= 6 for s in flat)} of {len(flat)} |")
    comp_summary = metrics.summarize_comparison(results)
    lines += [
        "", "## Summary",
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
    
    # Generate both chart versions
    charts.draw(OUT)
    charts_hallmark.draw(OUT)
    
    print(f"\n  {dim('Charts and reports saved to results/')}")
    print()


if __name__ == "__main__":
    import os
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
    print(f"  {dim('Gemini usage:')} {gemini.used}")