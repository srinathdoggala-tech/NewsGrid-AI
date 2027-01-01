"""Offline synthetic benchmark: tests Bayesian logistic regression + Thompson sampling + MC selector across 100 simulated reader populations and 5 seeds ($0 API cost).

Run:
    python bench.py
    python bench.py --fast   (20 populations x 2 seeds, for CI)
"""
import json
import math
import random
import sys
from pathlib import Path

import surrogate
from check_puzzle import LIMIT

OUT = Path(__file__).with_name("results") / "bench_report.json"


def _synth_bank(rng, day_idx):
    topics = ("sports", "entertainment", "current_affairs")
    bank = []
    for k in range(24):
        topic = topics[k % 3]
        in_hl = k % 2 == 0
        length = rng.randint(4, 9)
        bank.append({
            "id": f"W{k}",
            "topic": topic,
            "length": length,
            "in_any_hl": in_hl,
            "overlap": rng.uniform(0.05, 0.55) if in_hl else rng.uniform(0.0, 0.25),
            "day": day_idx,
        })
    return bank


def _pick_8(bank, w_vec, rng, use_tiers=True):
    """Select 8 items + clue tier {1,2,3} optimizing expected distance from [5,6] under w_vec."""
    best = None
    for _ in range(30):
        chosen = rng.sample(bank, 8)
        tiers = {it["id"]: (rng.choice((1, 2, 3)) if use_tiers else 1) for it in chosen}
        off = 0.0
        for persona in LIMIT:
            probs = []
            for it in chosen:
                own = 1.0 if it["topic"] == {"sports_fan": "sports", "entertainment_fan": "entertainment", "current_affairs_fan": "current_affairs"}[persona] else 0.0
                in_read = 1.0 if (own or it["in_any_hl"]) else 0.0
                t = tiers[it["id"]]
                x = [1.0, own, in_read, 1.0 if it["in_any_hl"] else 0.0, 1.0 if t == 2 else 0.0, 1.0 if t == 3 else 0.0, (it["length"] - 6.0) / 3.0, 0.2, it["overlap"]]
                probs.append(surrogate.predict_prob(w_vec, x))
            expected_s = sum(probs)
            off += max(5.0 - expected_s, expected_s - 6.0, 0.0)
        if best is None or off < best[0]:
            best = (off, chosen, tiers)
    return best[1], best[2]


def _simulate_play(chosen, tiers, w_true, rng):
    X, y, off, hits = [], [], 0, 0
    for persona, limit in LIMIT.items():
        solved, streak = 0, 0
        for it in chosen:
            if streak >= limit:
                break
            own = 1.0 if it["topic"] == {"sports_fan": "sports", "entertainment_fan": "entertainment", "current_affairs_fan": "current_affairs"}[persona] else 0.0
            in_read = 1.0 if (own or it["in_any_hl"]) else 0.0
            t = tiers[it["id"]]
            x = [1.0, own, in_read, 1.0 if it["in_any_hl"] else 0.0, 1.0 if t == 2 else 0.0, 1.0 if t == 3 else 0.0, (it["length"] - 6.0) / 3.0, min(1.0, solved * 0.08), it["overlap"]]
            ok = 1.0 if rng.random() < surrogate.predict_prob(w_true, x) else 0.0
            X.append(x)
            y.append(ok)
            if ok:
                solved += 1
                streak = 0
            else:
                streak += 1
        if 5 <= solved <= 6:
            hits += 1
        off += max(5 - solved, solved - 6, 0)
    return X, y, off, hits


def run_benchmark(n_readers=100, n_seeds=5):
    base_offs, learn_offs, base_hits, learn_hits = [], [], [], []
    briers_init, briers_final = [], []
    zero_w = [0.0] * surrogate.DIM
    for seed in range(n_seeds):
        rng = random.Random(1000 + seed)
        for _ in range(n_readers):
            # Random realistic reader world
            w_true = [
                rng.uniform(-0.8, 0.4),   # bias
                rng.uniform(0.8, 2.0),    # own_topic
                rng.uniform(1.2, 2.6),    # in_reading_set
                rng.uniform(0.4, 1.4),    # in_any_headline
                rng.uniform(-1.0, -0.2),  # tier2 harder
                rng.uniform(-1.9, -0.7),  # tier3 hardest
                rng.uniform(-0.7, 0.1),   # longer harder
                rng.uniform(0.3, 1.2),    # revealed letters help
                rng.uniform(0.1, 0.8),    # headline overlap helps
            ]
            train_X, train_y = [], []
            model = surrogate.fit_map([], [])
            for d in range(5):
                bank = _synth_bank(rng, d)
                w_ts = surrogate.sample_weights(model, rng)
                ch, tr = _pick_8(bank, w_ts, rng, use_tiers=True)
                X_d, y_d, _, _ = _simulate_play(ch, tr, w_true, rng)
                train_X.extend(X_d)
                train_y.extend(y_d)
                model = surrogate.fit_map(train_X, train_y)
            # Evaluate on 3 held-out synthetic days
            for d in range(5, 8):
                bank = _synth_bank(rng, d)
                ch_b, tr_b = _pick_8(bank, zero_w, rng, use_tiers=False)
                Xb, yb, off_b, hit_b = _simulate_play(ch_b, tr_b, w_true, rng)
                ch_l, tr_l = _pick_8(bank, model["w_map"], rng, use_tiers=True)
                Xl, yl, off_l, hit_l = _simulate_play(ch_l, tr_l, w_true, rng)
                base_offs.append(off_b)
                learn_offs.append(off_l)
                base_hits.append(hit_b / 3.0)
                learn_hits.append(hit_l / 3.0)
                briers_init.append(surrogate.brier_from_rows(Xl, yl, zero_w))
                briers_final.append(surrogate.brier_from_rows(Xl, yl, model["w_map"]))

    def mean(xs):
        return sum(xs) / len(xs)

    summary = {
        "populations": n_readers,
        "seeds": n_seeds,
        "total_eval_puzzles": len(base_offs),
        "baseline_mean_off_target": round(mean(base_offs), 3),
        "learned_mean_off_target": round(mean(learn_offs), 3),
        "off_target_delta": round(mean(learn_offs) - mean(base_offs), 3),
        "baseline_in_band_rate": round(mean(base_hits), 3),
        "learned_in_band_rate": round(mean(learn_hits), 3),
        "in_band_delta_pp": round((mean(learn_hits) - mean(base_hits)) * 100, 1),
        "brier_zero_prior": round(mean(briers_init), 4),
        "brier_learned": round(mean(briers_final), 4),
        "brier_reduction_pct": round((mean(briers_final) - mean(briers_init)) / mean(briers_init) * 100, 1),
    }
    return summary


if __name__ == "__main__":
    fast = "--fast" in sys.argv
    res = run_benchmark(n_readers=20 if fast else 100, n_seeds=2 if fast else 5)
    if not fast:
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res, indent=2))
    assert res["learned_mean_off_target"] < res["baseline_mean_off_target"], "surrogate should beat uncalibrated baseline"
    assert res["brier_learned"] < res["brier_zero_prior"], "learned Brier should beat zero prior"
    print("synthetic benchmark passed")
