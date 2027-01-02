"""Offline synthetic benchmark: compares uncalibrated baseline vs 6-cell learner.py table vs
9-feature Bayesian surrogate (unconstrained & monotonic-tier) + lexical-commonness ablation
across 100 simulated reader populations and 5 seeds ($0 API cost).

Run:
    python bench.py
    python bench.py --fast   (20 populations x 2 seeds, for CI)
"""
import json
import random
import sys
from pathlib import Path

import learner
import surrogate
from check_puzzle import LIMIT

OUT = Path(__file__).with_name("results") / "bench_report.json"
BASE_MIX = json.loads(Path(__file__).with_name("strategy.json").read_text(encoding="utf-8"))["mix"]
PERSONA_TOPIC = {"sports_fan": "sports", "entertainment_fan": "entertainment", "current_affairs_fan": "current_affairs"}


def _synth_bank(rng, day_idx):
    topics = ("sports", "entertainment", "current_affairs")
    pool_words = (
        "CRICKET", "STADIUM", "ROHIT", "WICKET", "CARLSEN", "CABRAL", "TROPHY", "KHAZAN",
        "CINEMA", "SINGER", "TRAILER", "DECEPTION", "KASDAN", "BALLET", "DRAMA", "OSCAR",
        "SUBSTRATE", "TARIFF", "SENATE", "PHONEPE", "ROCKET", "BUDGET", "BHASKAR", "ELECTION",
    )
    bank = []
    for k in range(24):
        topic = topics[k % 3]
        in_hl = k % 2 == 0
        ans = pool_words[k]
        bank.append({
            "id": f"W{k}",
            "answer": ans,
            "topic": topic,
            "kind": f"{topic}/{'headline' if in_hl else 'article'}",
            "length": len(ans),
            "commonness": surrogate.commonness_score(ans),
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
                own = 1.0 if it["topic"] == PERSONA_TOPIC[persona] else 0.0
                in_read = 1.0 if (own or it["in_any_hl"]) else 0.0
                t = tiers[it["id"]]
                x = [1.0, own, in_read, 1.0 if it["in_any_hl"] else 0.0, 1.0 if t == 2 else 0.0, 1.0 if t == 3 else 0.0, (it["length"] - 6.0) / 3.0, 0.2, it["overlap"]]
                probs.append(surrogate.predict_prob(w_vec, x))
            expected_s = sum(probs)
            off += max(5.0 - expected_s, expected_s - 6.0, 0.0)
        if best is None or off < best[0]:
            best = (off, chosen, tiers)
    return best[1], best[2]


def _pick_8_by_mix(bank, mix, rng):
    """Select 8 items following learner.py's 6-cell topic/place mix (always tier 1)."""
    by_kind = {}
    for it in bank:
        by_kind.setdefault(it["kind"], []).append(it)
    chosen = []
    for k, need in mix.items():
        avail = list(by_kind.get(k, []))
        rng.shuffle(avail)
        chosen.extend(avail[:need])
    if len(chosen) < 8:
        used = {it["id"] for it in chosen}
        rest = [it for it in bank if it["id"] not in used]
        rng.shuffle(rest)
        chosen.extend(rest[: 8 - len(chosen)])
    return chosen[:8], {it["id"]: 1 for it in chosen[:8]}


def _simulate_play(chosen, tiers, w_true, rng, pass_mode="two_pass", pass1_threshold=0.62, common_w=0.0):
    X, y, ev, off, hits = [], [], [], 0, 0
    for persona, limit in LIMIT.items():
        def _feat(it, rev):
            own = 1.0 if it["topic"] == PERSONA_TOPIC[persona] else 0.0
            in_read = 1.0 if (own or it["in_any_hl"]) else 0.0
            t = tiers[it["id"]]
            return [1.0, own, in_read, 1.0 if it["in_any_hl"] else 0.0, 1.0 if t == 2 else 0.0, 1.0 if t == 3 else 0.0, (it["length"] - 6.0) / 3.0, rev, it["overlap"]]

        def _p(it, rev):
            x = _feat(it, rev)
            z = surrogate._dot(w_true, x) + common_w * it["commonness"]
            return x, surrogate._sigmoid(z)

        solved, streak = 0, 0
        if pass_mode == "two_pass":
            remaining = list(chosen)
            p1 = [it for it in chosen if _p(it, 0.0)[1] >= pass1_threshold]
            for it in p1:
                if streak >= limit:
                    break
                remaining.remove(it)
                x, prob = _p(it, min(1.0, solved * 0.08))
                ok = 1.0 if rng.random() < prob else 0.0
                X.append(x)
                y.append(ok)
                ev.append([persona, it["kind"], bool(ok)])
                if ok:
                    solved += 1
                    streak = 0
                else:
                    streak += 1
            for it in remaining:
                if streak >= limit:
                    break
                x, prob = _p(it, min(1.0, solved * 0.08))
                ok = 1.0 if rng.random() < prob else 0.0
                X.append(x)
                y.append(ok)
                ev.append([persona, it["kind"], bool(ok)])
                if ok:
                    solved += 1
                    streak = 0
                else:
                    streak += 1
        else:
            for it in chosen:
                if streak >= limit:
                    break
                x, prob = _p(it, min(1.0, solved * 0.08))
                ok = 1.0 if rng.random() < prob else 0.0
                X.append(x)
                y.append(ok)
                ev.append([persona, it["kind"], bool(ok)])
                if ok:
                    solved += 1
                    streak = 0
                else:
                    streak += 1
        if 5 <= solved <= 6:
            hits += 1
        off += max(5 - solved, solved - 6, 0)
    return X, y, ev, off, hits


def _eval_strategy(mode, n_readers, n_seeds):
    offs, hits, briers_init, briers_base_rate, briers_final = [], [], [], [], []
    zero_w = [0.0] * surrogate.DIM
    for seed in range(n_seeds):
        rng = random.Random(1000 + seed)
        for _ in range(n_readers):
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
            common_w = rng.uniform(0.1, 0.6) if mode == "surrogate_with_commonness_world" else 0.0
            train_X, train_y, hist_ev = [], [], []
            cur_mix = dict(BASE_MIX)
            model = surrogate.fit_map([], [], monotonic_tiers=(mode == "surrogate_monotonic"))
            for d in range(5):
                bank = _synth_bank(rng, d)
                if mode == "baseline":
                    ch, tr = _pick_8(bank, zero_w, rng, use_tiers=False)
                elif mode == "learner_6cell":
                    ch, tr = _pick_8_by_mix(bank, cur_mix, rng)
                else:
                    w_ts = surrogate.sample_weights(model, rng)
                    ch, tr = _pick_8(bank, w_ts, rng, use_tiers=True)
                X_d, y_d, ev_d, _, _ = _simulate_play(ch, tr, w_true, rng, common_w=common_w)
                train_X.extend(X_d)
                train_y.extend(y_d)
                hist_ev.append(ev_d)
                if mode == "learner_6cell":
                    cur_mix = learner.best_mix(cur_mix, hist_ev)
                elif mode not in ("baseline",):
                    model = surrogate.fit_map(train_X, train_y, monotonic_tiers=(mode == "surrogate_monotonic"))

            rates = learner.solve_rates(hist_ev, cur_mix) if mode == "learner_6cell" else None
            for d in range(5, 8):
                bank = _synth_bank(rng, d)
                if mode == "baseline":
                    ch, tr = _pick_8(bank, zero_w, rng, use_tiers=False)
                elif mode == "learner_6cell":
                    ch, tr = _pick_8_by_mix(bank, cur_mix, rng)
                else:
                    ch, tr = _pick_8(bank, model["w_map"], rng, use_tiers=True)
                Xe, ye, eve, off_e, hit_e = _simulate_play(ch, tr, w_true, rng, common_w=common_w)
                offs.append(off_e)
                hits.append(hit_e / 3.0)
                briers_init.append(surrogate.brier_from_rows(Xe, ye, zero_w))
                briers_base_rate.append(surrogate.base_rate_brier(ye))
                if mode == "learner_6cell":
                    briers_final.append(learner.brier_score(eve, rates))
                else:
                    briers_final.append(surrogate.brier_from_rows(Xe, ye, model["w_map"]))

    mean = lambda xs: sum(xs) / len(xs)
    bm = mean(briers_final)
    br = mean(briers_base_rate)
    return {
        "mean_off_target": round(mean(offs), 3),
        "in_band_rate": round(mean(hits), 3),
        "brier_zero_prior": round(mean(briers_init), 4),
        "brier_base_rate": round(br, 4),
        "brier": round(bm, 4),
        "brier_skill_vs_base_rate": round(1.0 - bm / br, 4) if br > 0 else 0.0,
        "total_eval_puzzles": len(offs),
    }


def run_benchmark(n_readers=100, n_seeds=5):
    base = _eval_strategy("baseline", n_readers, n_seeds)
    cell = _eval_strategy("learner_6cell", n_readers, n_seeds)
    surr = _eval_strategy("surrogate_9feat", n_readers, n_seeds)
    mono = _eval_strategy("surrogate_monotonic", n_readers, n_seeds)
    summary = {
        "populations": n_readers,
        "seeds": n_seeds,
        "total_eval_puzzles": base["total_eval_puzzles"],
        "simulator": "two_pass_crossing_aware",
        # Legacy flat keys kept for dashboard/back-compat
        "baseline_mean_off_target": base["mean_off_target"],
        "learner_6cell_mean_off_target": cell["mean_off_target"],
        "learned_mean_off_target": surr["mean_off_target"],
        "off_target_delta": round(surr["mean_off_target"] - base["mean_off_target"], 3),
        "off_target_delta_vs_6cell": round(surr["mean_off_target"] - cell["mean_off_target"], 3),
        "baseline_in_band_rate": base["in_band_rate"],
        "learner_6cell_in_band_rate": cell["in_band_rate"],
        "learned_in_band_rate": surr["in_band_rate"],
        "in_band_delta_pp": round((surr["in_band_rate"] - base["in_band_rate"]) * 100, 1),
        "in_band_delta_vs_6cell_pp": round((surr["in_band_rate"] - cell["in_band_rate"]) * 100, 1),
        "brier_zero_prior": surr["brier_zero_prior"],
        "brier_base_rate": surr["brier_base_rate"],
        "brier_learner_6cell": cell["brier"],
        "brier_learned": surr["brier"],
        "brier_reduction_pct": round((surr["brier"] - surr["brier_zero_prior"]) / surr["brier_zero_prior"] * 100, 1),
        "brier_skill_vs_base_rate": surr["brier_skill_vs_base_rate"],
        "arms": {
            "baseline_w0": base,
            "learner_6cell_table": cell,
            "surrogate_9feat": surr,
            "surrogate_monotonic_tiers": mono,
        },
    }
    return summary


if __name__ == "__main__":
    fast = "--fast" in sys.argv
    res = run_benchmark(n_readers=10 if fast else 100, n_seeds=2 if fast else 5)
    if not fast:
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res, indent=2))
    assert res["learned_mean_off_target"] < res["baseline_mean_off_target"], "surrogate should beat uncalibrated baseline"
    assert res["learned_mean_off_target"] < res["learner_6cell_mean_off_target"], "surrogate should beat 6-cell learner.py"
    assert res["brier_learned"] < res["brier_learner_6cell"], "surrogate Brier should beat 6-cell learner.py"
    print("synthetic benchmark passed")
