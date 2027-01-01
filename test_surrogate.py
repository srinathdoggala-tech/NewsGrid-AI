"""Run: python test_surrogate.py (pure-stdlib Bayesian logistic regression, Thompson sampling, MC, and tier selection)"""
import json
import random

import creator
import surrogate

# 1. MAP fit recovers sign of strong positive and negative features
rng = random.Random(7)
w_true = [0.0, 1.5, 2.0, 0.8, -0.8, -1.6, -0.3, 1.0, 0.5]
X, y = [], []
for _ in range(400):
    x = [
        1.0,
        float(rng.random() < 0.35),
        float(rng.random() < 0.5),
        float(rng.random() < 0.5),
        float(rng.random() < 0.33),
        float(rng.random() < 0.33),
        rng.uniform(-1.0, 1.0),
        rng.uniform(0.0, 0.7),
        rng.uniform(0.0, 0.5),
    ]
    y.append(1.0 if rng.random() < surrogate.predict_prob(w_true, x) else 0.0)
    X.append(x)

model = surrogate.fit_map(X, y)
assert model["n_obs"] == 400
assert model["w_map"][2] > 0.8, f"expected positive in_reading_set, got {model['w_map'][2]}"
assert model["w_map"][5] < -0.5, f"expected negative tier3, got {model['w_map'][5]}"
b0 = surrogate.brier_from_rows(X, y, [0.0] * surrogate.DIM)
b1 = surrogate.brier_from_rows(X, y, model["w_map"])
assert b1 < b0, (b0, b1)

# 2. Thompson sampling draws vary around MAP
draws = [surrogate.sample_weights(model, rng) for _ in range(5)]
assert any(d != draws[0] for d in draws[1:])

# 3. Censored observation extractor skips unreached clues
sample = json.load(open("sample_puzzle.json", encoding="utf-8"))
Xo, yo = surrogate.puzzle_observations(sample)
assert len(Xo) == sum(len(p["attempts"]) for p in sample["plays"])
assert all(len(r) == surrogate.DIM for r in Xo)

# 4. Crossing-aware MC & tier coordinate ascent select valid tiers
pool = {}
for wd in sample["words"]:
    pool[wd["answer"]] = {
        "kind": f"{wd['topic']}/article",
        "clue": wd["clue"],
        "tiers": {1: wd["clue"], 2: f"Paraphrase: {wd['clue']}", 3: f"Deep detail: {wd['clue']}"},
        "article": {"title": wd["source"]["title"], "url": wd["source"]["url"], "published_date": wd["source"]["published_date"]},
    }
tiers, clues, info = surrogate.select_tiers_for_layout(sample["words"], pool, model["w_map"], n_mc=60, seed=0)
assert set(tiers) == {wd["id"] for wd in sample["words"]} and all(t in (1, 2, 3) for t in tiers.values())
assert 0.0 <= info["in_band_rate"] <= 1.0

# 5. creator._candidates captures optional clue_tier2/clue_tier3 while rejecting leaks in secondary tiers
arts = [{"topic": "sports", "title": "Rohit hits ton", "text": "Rohit scored a brilliant century in Mumbai.", "url": "https://e.com/1", "published_date": "2027-01-01"}]
orig_ask = creator.ask
try:
    creator.ask = lambda p, s, **kw: [{
        "article": 0,
        "answer": "ROHIT",
        "quote": arts[0]["text"],
        "clue": "Indian skipper who hit a Mumbai century",
        "clue_tier2": "Opener behind a ton in Mumbai",
        "clue_tier3": "Rohit scored in Mumbai",  # leaks answer -> must be dropped!
    }]
    found = creator._candidates(arts, [], set(), avoid_answers=set())
    assert set(found["ROHIT"]["tiers"]) == {1, 2}, found["ROHIT"]["tiers"]
finally:
    creator.ask = orig_ask

# 6. creator.pack_from_pool attaches topic before calling select_tiers_for_layout (regression test for KeyError: 'topic')
base_mix = json.load(open("strategy.json", encoding="utf-8"))["mix"]
pool_for_pack = {}
for wd in sample["words"]:
    pool_for_pack[wd["answer"]] = {
        "kind": f"{wd['topic']}/article",
        "clue": wd["clue"],
        "tiers": {1: wd["clue"], 2: f"Alt: {wd['clue']}"},
        "article": {"title": wd["source"]["title"], "url": wd["source"]["url"], "published_date": "2026-12-30"},
    }
packed, p_kinds, p_tiers, p_mc, _ = creator.pack_from_pool(
    pool_for_pack, {"mix": base_mix, "rules": []},
    [{"published_date": "2026-12-30", "title": "t"}],
    "pack-test", surrogate_w=model["w_map"], seed=0
)
assert len(packed["words"]) == 8 and set(p_tiers) == {w["id"] for w in packed["words"]} and p_mc is not None

print("surrogate & clue-tier tests passed")
