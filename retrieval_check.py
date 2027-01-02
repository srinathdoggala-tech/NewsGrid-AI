"""Deterministic non-LLM lexical-retrieval sanity check player ($0, stdlib only).

Plays every paired sbase-* and sfinal-* puzzle strictly using clue/headline token overlap and length/crossing
constraints (zero LLM calls), testing whether difficulty calibration transfers beyond Gemini's quirks.

Run:
    python retrieval_check.py
"""
import json
import math
import re
from pathlib import Path

from check_puzzle import LIMIT
from learner import HIGH, LOW, off_target, scores
from player import FAVOURITE

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
STOP = {
    "the", "and", "for", "with", "that", "this", "from", "into", "over", "what", "when", "where",
    "whose", "which", "about", "after", "before", "under", "their", "there", "they", "have", "been",
    "will", "more", "than", "also", "said", "says", "his", "her", "its", "was", "were", "are",
}


def _tokens(text):
    return [w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(w) >= 3 and w not in STOP]


def _word_cells(word):
    down = word["direction"] == "down"
    return [(word["row"] + i * down, word["col"] + i * (not down)) for i in range(len(word["answer"]))]


def _difficulty_score(word, persona, idf, all_hl_tokens, revealed_frac):
    """Non-LLM solvability heuristic combining persona topic access, headline visibility, TF-IDF overlap, length, and crossings."""
    ans_l = word["answer"].lower()
    own = 1.0 if word["topic"] == FAVOURITE[persona] else 0.0
    in_hl = 1.0 if ans_l in _tokens(word["source"]["title"]) else 0.0
    in_any = 1.0 if ans_l in all_hl_tokens else 0.0
    clue_toks = set(_tokens(word["clue"]))
    hl_toks = set(_tokens(word["source"]["title"]))
    overlap_w = sum(idf.get(t, 1.0) for t in (clue_toks & hl_toks))
    norm = math.sqrt(max(1, len(clue_toks)))
    ov = min(1.0, overlap_w / (2.5 * norm))
    len_pen = (len(word["answer"]) - 5.5) * 0.14
    z = -0.35 + 1.05 * own + 0.90 * in_hl + 0.45 * in_any + 0.70 * ov + 1.10 * revealed_frac - len_pen
    return 1.0 / (1.0 + math.exp(-z))


def play_retrieval(puzzle, threshold=0.56):
    words = {w["id"]: w for w in puzzle["words"]}
    docs = [_tokens(w["source"]["title"] + " " + w["clue"]) for w in puzzle["words"]]
    df = {}
    for d in docs:
        for t in set(d):
            df[t] = df.get(t, 0) + 1
    n_docs = max(1, len(docs))
    idf = {t: math.log((n_docs + 1.0) / (c + 0.5)) + 1.0 for t, c in df.items()}
    all_hl_tokens = {t for w in puzzle["words"] for t in _tokens(w["source"]["title"])}

    plays = []
    for persona, limit in LIMIT.items():
        remaining = list(words)
        known = set()
        solved, streak = 0, 0
        attempts = []
        while remaining and streak < limit:
            def _sc(wid):
                wd = words[wid]
                cells = _word_cells(wd)
                rev = sum(1 for c in cells if c in known) / len(cells)
                return _difficulty_score(wd, persona, idf, all_hl_tokens, rev)
            wid = max(remaining, key=_sc)
            remaining.remove(wid)
            prob = _sc(wid)
            ok = prob >= threshold
            attempts.append({"word": wid, "guess": words[wid]["answer"] if ok else ""})
            if ok:
                solved += 1
                streak = 0
                known.update(_word_cells(words[wid]))
            else:
                streak += 1
        plays.append({"persona": persona, "attempts": attempts, "gave_up": streak >= limit, "words_solved": solved})
    return plays


def main():
    base_files = sorted(OUT.glob("sbase-*.json"), key=lambda p: int(p.stem.split("-")[1]))
    final_files = sorted(OUT.glob("sfinal-*.json"), key=lambda p: int(p.stem.split("-")[1]))
    word_files = sorted(OUT.glob("sword-*.json"), key=lambda p: int(p.stem.split("-")[1]))
    if not base_files or len(base_files) != len(final_files):
        print("No paired sbase-*/sfinal-* files found.")
        return

    rows = []
    for idx, (bf, ff) in enumerate(zip(base_files, final_files)):
        bp = json.loads(bf.read_text(encoding="utf-8"))
        fp = json.loads(ff.read_text(encoding="utf-8"))
        b_plays = play_retrieval(bp)
        f_plays = play_retrieval(fp)
        row = {
            "day": fp["news_date"],
            "base_scores": scores(b_plays),
            "base_off": off_target(b_plays),
            "final_scores": scores(f_plays),
            "final_off": off_target(f_plays),
        }
        if len(word_files) == len(final_files):
            wp = json.loads(word_files[idx].read_text(encoding="utf-8"))
            w_plays = play_retrieval(wp)
            row["word_scores"] = scores(w_plays)
            row["word_off"] = off_target(w_plays)
        rows.append(row)

    b_mean = sum(r["base_off"] for r in rows) / len(rows)
    f_mean = sum(r["final_off"] for r in rows) / len(rows)
    b_hits = sum(LOW <= v <= HIGH for r in rows for v in r["base_scores"].values())
    f_hits = sum(LOW <= v <= HIGH for r in rows for v in r["final_scores"].values())
    total_p = len(rows) * 3
    report = {
        "player_type": "deterministic_tfidf_retrieval_non_llm",
        "n_days": len(rows),
        "baseline_mean_off_target": round(b_mean, 3),
        "surrogate_mean_off_target": round(f_mean, 3),
        "delta_off_target": round(f_mean - b_mean, 3),
        "baseline_in_band_rate": round(b_hits / total_p, 3),
        "surrogate_in_band_rate": round(f_hits / total_p, 3),
        "days": rows,
    }
    msg = f"Non-LLM TF-IDF retrieval check (n={len(rows)} days): sbase {b_mean:.2f} ({b_hits}/{total_p})"
    if len(word_files) == len(final_files):
        w_mean = sum(r["word_off"] for r in rows) / len(rows)
        w_hits = sum(LOW <= v <= HIGH for r in rows for v in r["word_scores"].values())
        report["word_only_mean_off_target"] = round(w_mean, 3)
        report["word_only_in_band_rate"] = round(w_hits / total_p, 3)
        msg += f" | sword {w_mean:.2f} ({w_hits}/{total_p})"
    msg += f" | sfinal {f_mean:.2f} ({f_hits}/{total_p})"
    (OUT / "retrieval_check.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(msg)


if __name__ == "__main__":
    main()
