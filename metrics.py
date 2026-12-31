"""Quantitative evaluation metrics for puzzles, calibration, ambiguity, clue quality, and learning progress."""
from statistics import mean

from check_puzzle import LIMIT
from creator import LAZY, _leaks
from learner import HIGH, LOW, off_target, scores


def _crossings(puzzle):
    filled = sum(ch != "#" for row in puzzle["grid"] for ch in row)
    return sum(len(w["answer"]) for w in puzzle["words"]) - filled


def _grid_fill(puzzle):
    total = len(puzzle["grid"]) * len(puzzle["grid"][0])
    filled = sum(ch != "#" for row in puzzle["grid"] for ch in row)
    return round(filled / total, 4) if total else 0.0


def puzzle_metrics(puzzle, creator_stats=None):
    """Measure quality, difficulty, ambiguity proxy, and structural properties of one played puzzle."""
    words = {w["id"]: w for w in puzzle["words"]}
    clue_lens = [len(w["clue"].split()) for w in puzzle["words"]]
    leak_free = sum(1 for w in puzzle["words"] if not _leaks(w["answer"], w["clue"]))
    non_lazy = sum(1 for w in puzzle["words"] if not LAZY.search(w["clue"]))
    unique_sources = len({w["source"]["url"] for w in puzzle["words"]})
    topic_counts = {}
    for w in puzzle["words"]:
        topic_counts[w["topic"]] = topic_counts.get(w["topic"], 0) + 1

    total_attempts, total_correct, wrong_nonempty, wrong_empty, give_ups = 0, 0, 0, 0, 0
    for play in puzzle.get("plays", []):
        if play.get("gave_up"):
            give_ups += 1
        for a in play.get("attempts", []):
            total_attempts += 1
            if a["guess"] == words[a["word"]]["answer"]:
                total_correct += 1
            elif a["guess"]:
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
        "crossings": _crossings(puzzle),
        "grid_fill_ratio": _grid_fill(puzzle),
        "avg_clue_words": round(mean(clue_lens), 2) if clue_lens else 0.0,
        "max_clue_words": max(clue_lens) if clue_lens else 0,
        "leak_free_rate": round(leak_free / len(puzzle["words"]), 3) if puzzle["words"] else 1.0,
        "non_lazy_rate": round(non_lazy / len(puzzle["words"]), 3) if puzzle["words"] else 1.0,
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


def summarize_comparison(compare_entries):
    """Aggregate paired first-vs-learned play scores across unseen days."""
    summary = {}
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
    summary["delta"] = {
        "off_target_per_puzzle": round(summary["learned"]["mean_off_target_per_puzzle"] - summary["first"]["mean_off_target_per_puzzle"], 3),
        "target_hit_rate": round(summary["learned"]["target_hit_rate"] - summary["first"]["target_hit_rate"], 3),
    }
    return summary
