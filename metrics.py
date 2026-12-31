"""Quantitative evaluation metrics for puzzles, calibration, constraints, ambiguity, clue quality, and significance."""
import random
from collections import Counter
from statistics import mean

from check_puzzle import LIMIT
from creator import LAZY, _is_generic_answer, _is_partial_proper_noun, _is_poor_taste, _leaks
from learner import HIGH, LOW, off_target, scores


def _word_cells(word):
    down = word["direction"] == "down"
    return [(word["row"] + i * down, word["col"] + i * (not down)) for i in range(len(word["answer"]))]


def _crossings(puzzle):
    filled = sum(ch != "#" for row in puzzle["grid"] for ch in row)
    return sum(len(w["answer"]) for w in puzzle["words"]) - filled


def _grid_fill(puzzle):
    total = len(puzzle["grid"]) * len(puzzle["grid"][0])
    filled = sum(ch != "#" for row in puzzle["grid"] for ch in row)
    return round(filled / total, 4) if total else 0.0


def puzzle_metrics(puzzle, creator_stats=None):
    """Measure quality, constraint compliance, difficulty, ambiguity proxy, and structure of one played puzzle."""
    words = {w["id"]: w for w in puzzle["words"]}
    clue_lens = [len(w["clue"].split()) for w in puzzle["words"]]
    leak_free = sum(1 for w in puzzle["words"] if not _leaks(w["answer"], w["clue"]))
    non_lazy = sum(1 for w in puzzle["words"] if not LAZY.search(w["clue"]))
    generic_count = sum(1 for w in puzzle["words"] if _is_generic_answer(w["answer"]))
    partial_count = sum(1 for w in puzzle["words"] if _is_partial_proper_noun(w["answer"]))
    taste_flags = sum(1 for w in puzzle["words"] if _is_poor_taste(w["answer"], w["clue"], title=w["source"].get("title", "")))
    unique_sources = len({w["source"]["url"] for w in puzzle["words"]})
    topic_counts = {}
    for w in puzzle["words"]:
        topic_counts[w["topic"]] = topic_counts.get(w["topic"], 0) + 1

    total_attempts, total_correct, wrong_nonempty, wrong_empty, give_ups = 0, 0, 0, 0, 0
    nonempty_guesses, crossing_violations, wrong_length_guesses = 0, 0, 0
    for play in puzzle.get("plays", []):
        if play.get("gave_up"):
            give_ups += 1
        known = {}
        for a in play.get("attempts", []):
            total_attempts += 1
            w = words[a["word"]]
            g = a["guess"]
            if g:
                nonempty_guesses += 1
                if len(g) != len(w["answer"]):
                    wrong_length_guesses += 1
                if any(cell in known and (idx >= len(g) or g[idx] != known[cell]) for idx, cell in enumerate(_word_cells(w))):
                    crossing_violations += 1
            if g == w["answer"]:
                total_correct += 1
                for idx, cell in enumerate(_word_cells(w)):
                    known[cell] = g[idx]
            elif g:
                wrong_nonempty += 1
            else:
                wrong_empty += 1

    misses = wrong_nonempty + wrong_empty
    persona_scores = scores(puzzle["plays"]) if puzzle.get("plays") else {}
    target_hits = sum(1 for s in persona_scores.values() if LOW <= s <= HIGH)
    midpoint_mae = round(mean(abs(s - (LOW + HIGH) / 2) for s in persona_scores.values()), 3) if persona_scores else None

    out = {
        "puzzle_id": puzzle["puzzle_id"],
        "news_date": puzzle["news_date"],
        "scores": persona_scores,
        "off_target": off_target(puzzle["plays"]) if puzzle.get("plays") else None,
        "target_hits": target_hits,
        "total_personas": len(persona_scores),
        "give_ups": give_ups,
        "midpoint_mae": midpoint_mae,
        "solve_accuracy": round(total_correct / total_attempts, 3) if total_attempts else None,
        "ambiguity_proxy_wrong_guess_rate": round(wrong_nonempty / misses, 3) if misses else 0.0,
        "wrong_nonempty_guesses": wrong_nonempty,
        "wrong_empty_guesses": wrong_empty,
        "crossing_violations": crossing_violations,
        "crossing_violation_rate": round(crossing_violations / nonempty_guesses, 4) if nonempty_guesses else 0.0,
        "wrong_length_guesses": wrong_length_guesses,
        "wrong_length_rate": round(wrong_length_guesses / nonempty_guesses, 4) if nonempty_guesses else 0.0,
        "crossings": _crossings(puzzle),
        "grid_fill_ratio": _grid_fill(puzzle),
        "avg_clue_words": round(mean(clue_lens), 2) if clue_lens else 0.0,
        "max_clue_words": max(clue_lens) if clue_lens else 0,
        "leak_free_rate": round(leak_free / len(puzzle["words"]), 3) if puzzle["words"] else 1.0,
        "non_lazy_rate": round(non_lazy / len(puzzle["words"]), 3) if puzzle["words"] else 1.0,
        "generic_answer_count": generic_count,
        "partial_noun_count": partial_count,
        "taste_flag_count": taste_flags,
        "unique_sources": unique_sources,
        "topic_counts": topic_counts,
    }
    if creator_stats:
        checked = creator_stats.get("editor_checked", 0)
        rejected = creator_stats.get("editor_rejected", 0)
        out["creator_stats"] = {
            "raw_candidates": creator_stats.get("raw_candidates", 0),
            "code_rejected": creator_stats.get("code_rejected", 0),
            "editor_checked": checked,
            "editor_rejected": rejected,
            "editor_rejection_rate": round(rejected / checked, 3) if checked else 0.0,
            "pool_size": creator_stats.get("pool_size", 0),
            "mix_changed": creator_stats.get("mix_changed", False),
            "own_headline_matches": creator_stats.get("own_headline_matches", 0),
            "headline_words": creator_stats.get("headline_words", 0),
        }
    return out


def cross_day_repeats(puzzles):
    """Return {answer: [puzzle_ids]} for answers appearing in more than one puzzle."""
    seen = {}
    for p in puzzles:
        for w in p.get("words", []):
            seen.setdefault(w["answer"], []).append(p["puzzle_id"])
    return {ans: ids for ans, ids in sorted(seen.items()) if len(ids) > 1}


def paired_bootstrap_ci(diffs, n_boot=2000, seed=0):
    """Deterministic paired bootstrap 95% confidence interval and sign-flip permutation p-value."""
    if not diffs:
        return {"mean_diff": 0.0, "ci95_low": 0.0, "ci95_high": 0.0, "permutation_p": 1.0, "n_pairs": 0}
    rng = random.Random(seed)
    n = len(diffs)
    observed = mean(diffs)
    boots = sorted(mean(rng.choice(diffs) for _ in range(n)) for _ in range(n_boot))
    lo = boots[int(0.025 * (n_boot - 1))]
    hi = boots[int(0.975 * (n_boot - 1))]
    # Exact sign-flip test when n <= 12, otherwise Monte Carlo
    if n <= 12:
        total = 1 << n
        extreme = 0
        for mask in range(total):
            flipped = sum((-d if (mask >> i) & 1 else d) for i, d in enumerate(diffs)) / n
            if abs(flipped) >= abs(observed) - 1e-12:
                extreme += 1
        p_val = extreme / total
    else:
        extreme = sum(1 for _ in range(n_boot) if abs(mean(d if rng.random() < 0.5 else -d for d in diffs)) >= abs(observed) - 1e-12)
        p_val = (extreme + 1) / (n_boot + 1)
    return {
        "mean_diff": round(observed, 3),
        "ci95_low": round(lo, 3),
        "ci95_high": round(hi, 3),
        "permutation_p": round(p_val, 4),
        "n_pairs": n,
    }


def summarize_comparison(compare_entries):
    """Aggregate paired first-vs-learned play scores across unseen days with bootstrap CI + permutation p-value."""
    summary = {}
    paired_diffs = []
    for strategy in ("first", "learned"):
        all_off, all_hits, all_scores, by_persona = [], 0, [], {}
        total_plays = 0
        for persona in LIMIT:
            vals = [run[persona] for day in compare_entries for run in day[strategy]]
            hits = sum(LOW <= v <= HIGH for v in vals)
            by_persona[persona] = {
                "scores": vals,
                "mean": round(mean(vals), 3) if vals else 0.0,
                "target_hits": hits,
                "total": len(vals),
                "target_hit_rate": round(hits / len(vals), 3) if vals else 0.0,
                "mae_from_midpoint": round(mean(abs(v - (LOW + HIGH) / 2) for v in vals), 3) if vals else 0.0,
            }
            all_scores.extend(vals)
            all_hits += hits
            total_plays += len(vals)
        for day in compare_entries:
            for run in day[strategy]:
                all_off.append(sum(max(LOW - run[p], run[p] - HIGH, 0) for p in LIMIT))
        summary[strategy] = {
            "by_persona": by_persona,
            "total_target_hits": all_hits,
            "total_persona_plays": total_plays,
            "target_hit_rate": round(all_hits / total_plays, 3) if total_plays else 0.0,
            "mean_off_target_per_puzzle": round(mean(all_off), 3) if all_off else 0.0,
            "mean_words_solved": round(mean(all_scores), 3) if all_scores else 0.0,
        }
    day_rows = []
    for day in compare_entries:
        f_ots = [sum(max(LOW - run[p], run[p] - HIGH, 0) for p in LIMIT) for run in day["first"]]
        l_ots = [sum(max(LOW - run[p], run[p] - HIGH, 0) for p in LIMIT) for run in day["learned"]]
        f_mean = mean(f_ots) if f_ots else 0.0
        l_mean = mean(l_ots) if l_ots else 0.0
        day_rows.append({
            "day": day.get("day", ""),
            "first_mean": round(f_mean, 3),
            "learned_mean": round(l_mean, 3),
            "diff": round(l_mean - f_mean, 3),
        })
        for f_run, l_run in zip(day["first"], day["learned"]):
            f_ot = sum(max(LOW - f_run[p], f_run[p] - HIGH, 0) for p in LIMIT)
            l_ot = sum(max(LOW - l_run[p], l_run[p] - HIGH, 0) for p in LIMIT)
            paired_diffs.append(l_ot - f_ot)
    summary["delta"] = {
        "off_target_per_puzzle": round(summary["learned"]["mean_off_target_per_puzzle"] - summary["first"]["mean_off_target_per_puzzle"], 3),
        "target_hit_rate": round(summary["learned"]["target_hit_rate"] - summary["first"]["target_hit_rate"], 3),
        "significance": paired_bootstrap_ci(paired_diffs),
    }
    summary["day_level"] = {
        "n_days": len(day_rows),
        "by_day": day_rows,
        "mean_day_diff": round(mean(d["diff"] for d in day_rows), 3) if day_rows else 0.0,
    }
    return summary
