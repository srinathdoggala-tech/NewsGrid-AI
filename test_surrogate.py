"""Run: python test_surrogate.py (pure-stdlib Bayesian logistic regression, Thompson sampling, MC, and tier selection)"""
import json
import random

import creator
import surrogate

# 1. MAP fit recovers sign of strong positive and negative features
rng = random.Random(7)
w_true = [0.0, 1.5, 2.0, 0.8, -0.8, -1.6, -0.3, 1.0, 0.5, 1.4, 0.6]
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
        rng.choice((0.0, 0.5, 1.0)),
        rng.uniform(-1.0, 1.0),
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

# 7. force_tier1=True locks every tier to 1 (3-arm word-selection vs tier-selection ablation)
_, _, t_forced, mc_forced, _ = creator.pack_from_pool(
    pool_for_pack, {"mix": base_mix, "rules": []},
    [{"published_date": "2026-12-30", "title": "t"}],
    "pack-word-only", surrogate_w=model["w_map"], seed=0, force_tier1=True
)
assert set(t_forced.values()) == {1} and mc_forced["pass_mode"] == "exact_256_dp"

# 8. Two-pass MC vs one-pass MC, base-rate Brier, BSS, tier_diagnostics, commonness_score, and monotonic_tiers
mc_2p = surrogate.mc_score_layout(sample["words"], t_forced, {w["id"]: w["clue"] for w in sample["words"]}, {w["id"]: w["source"]["title"] for w in sample["words"]}, model["w_map"], n_mc=80, seed=1, pass_mode="two_pass")
mc_1p = surrogate.mc_score_layout(sample["words"], t_forced, {w["id"]: w["clue"] for w in sample["words"]}, {w["id"]: w["source"]["title"] for w in sample["words"]}, model["w_map"], n_mc=80, seed=1, pass_mode="one_pass")
assert mc_2p["pass_mode"] == "two_pass" and mc_1p["pass_mode"] == "one_pass"
assert 0.0 <= mc_2p["in_band_rate"] <= 1.0 and 0.0 <= mc_1p["in_band_rate"] <= 1.0
br = surrogate.base_rate_brier([1.0, 1.0, 1.0, 0.0])
assert abs(br - 0.1875) < 1e-9
assert abs(surrogate.brier_skill_score(0.09375, br) - 0.5) < 1e-9
td_inv = surrogate.tier_diagnostics([0, 0, 0, 0, 0.49, -0.56, 0, 0, 0])
assert td_inv["tier2_sign_inverted"] is True and td_inv["strict_monotonic"] is False
mono_model = surrogate.fit_map(X, y, monotonic_tiers=True)
assert mono_model["w_map"][5] <= mono_model["w_map"][4] <= 0.0
assert -1.0 <= surrogate.commonness_score("THEATER") <= 1.0
assert surrogate.commonness_score("THEATER") > surrogate.commonness_score("XZQJKV")

# 9. Non-LLM deterministic retrieval player runs cleanly and obeys miss limits
import retrieval_check
rp = retrieval_check.play_retrieval(sample)
assert len(rp) == 3 and all(0 <= p["words_solved"] <= 8 for p in rp)

# 10. Two-stage Stage-A analytic pre-ranking -> Stage-B 2-pass MC returns diverse top_k layouts
a_score = surrogate.analytic_score_layout(
    sample["words"], t_forced, {w["id"]: w["clue"] for w in sample["words"]},
    {w["id"]: w["source"]["title"] for w in sample["words"]}, model["w_map"],
)
assert isinstance(a_score, float) and -10.0 <= a_score <= 10.0
ans_kinds = {w["answer"]: f"{w['topic']}/article" for w in sample["words"]}
ranked = surrogate.rank_layouts_stage_a(
    [(base_mix, {"words": sample["words"]}), (base_mix, {"words": sample["words"]})],
    ans_kinds, pool_for_pack, model["w_map"], top_k=6,
)
assert len(ranked) == 1, "Stage-A should deduplicate identical word sets"

# 11. Exact 256-state DP sums to 1.0, agrees with brute-force 2^8 enumeration to <1e-12, and supports Shapley/log-odds
dp_res = surrogate.exact_dp_score_layout(
    sample["words"], t_forced, {w["id"]: w["clue"] for w in sample["words"]},
    {w["id"]: w["source"]["title"] for w in sample["words"]}, model["w_map"],
    orders=("confidence",),
)
for persona, pd in dp_res["per_persona"].items():
    assert abs(sum(pd["dist"]) - 1.0) < 1e-5, (persona, sum(pd["dist"]))
    assert 0.0 <= pd["p_in_band"] <= 1.0 and 0.0 <= pd["p_gave_up"] <= 1.0

# Exact brute-force check on 1 order (sports_fan, limit=3)
words_s = sorted(sample["words"], key=lambda wd: dp_res["pred_probs"][f"sports_fan|{wd['id']}"], reverse=True)
cm = {wd["id"]: set(surrogate._word_cells(wd)) for wd in words_s}
bx = {
    wd["id"]: surrogate.extract_features("sports_fan", wd["answer"], wd["topic"], wd["clue"], wd["source"]["title"], 1, 0.0)
    for wd in words_s
}
dp_single = surrogate._exact_dp_one_order(words_s, cm, bx, model["w_map"], 3)
bf_dist = [0.0] * 9
def dfs_bf(t, solved_mask, streak, prob):
    if t == 8 or streak >= 3:
        bf_dist[solved_mask.bit_count()] += prob
        return
    known = set()
    for u in range(t):
        if solved_mask & (1 << u):
            known.update(cm[words_s[u]["id"]])
    rev = sum(1 for c in cm[words_s[t]["id"]] if c in known) / len(cm[words_s[t]["id"]])
    xt = list(bx[words_s[t]["id"]])
    xt[7] = rev
    p = surrogate.predict_prob(model["w_map"], xt)
    dfs_bf(t + 1, solved_mask | (1 << t), 0, prob * p)
    dfs_bf(t + 1, solved_mask, streak + 1, prob * (1.0 - p))
dfs_bf(0, 0, 0, 1.0)
assert max(abs(a - b) for a, b in zip(dp_single["dist"], bf_dist)) < 1e-12, "exact DP drifted from brute force"

attr = surrogate.word_log_odds_attribution(
    "sports_fan", sample["words"][0], sample["words"][0]["clue"],
    sample["words"][0]["source"]["title"], 1, 0.25, model["w_map"], hl_solvable=1.0
)
assert set(attr["contribs"]) == set(surrogate.FEATURE_NAMES) and 0.0 < attr["prob"] < 1.0

# 12. Dynamic geographic fragment guard catches CAPE/ANGELES/LANKA without blocking ROHIT
assert creator._is_partial_proper_noun("CAPE", "Cape Verde beats Argentina", "Cape Verde won.")
assert creator._is_partial_proper_noun("ANGELES", "Los Angeles hosts games", "In Los Angeles today.")
assert creator._is_partial_proper_noun("LANKA", "Sri Lanka tours India", "Sri Lanka lost.")
assert not creator._is_partial_proper_noun("ROHIT", "Rohit Sharma hits ton", "Rohit Sharma scored.")
assert not creator._is_partial_proper_noun("INDIA", "India wins Test", "India won by 6 runs.")

# 13. Blind headline solvability check never leaks answers and scores 1.0/0.5/0.0 accurately
orig_ask2 = creator.ask
hl_prompts = []
try:
    creator.ask = lambda p, s, **kw: (hl_prompts.append(p), [{"n": 0, "guesses": ["ROHIT"]}, {"n": 1, "guesses": ["VIRAT", "GILLZ"]}])[1]
    hp = {
        "ROHIT": {"clue": "Indian skipper hitting Mumbai ton", "tiers": {1: "Indian skipper hitting Mumbai ton"}, "article": {"title": "Captain leads India in Mumbai"}},
        "GILLZ": {"clue": "Young opener in Test squad", "tiers": {1: "Young opener in Test squad"}, "article": {"title": "India names Test squad"}},
    }
    creator._headline_check(hp, enabled=True)
    assert hp["ROHIT"]["hl_solvable"][1] == 1.0 and hp["ROHIT"]["hl_ambiguity"][1] == 0.0
    assert hp["GILLZ"]["hl_solvable"][1] == 0.5 and hp["GILLZ"]["hl_ambiguity"][1] == 0.5
    assert "ROHIT" not in hl_prompts[0] and "GILLZ" not in hl_prompts[0], "answer leaked to blind headline check!"
finally:
    creator.ask = orig_ask2

# 14. player_fingerprint reacts to GEMINI_PLAYER_MODEL (cross-model isolation lock)
import os, player
fp_a = player.player_fingerprint()
old_pm = os.environ.get("GEMINI_PLAYER_MODEL")
try:
    os.environ["GEMINI_PLAYER_MODEL"] = "cross-model-test-id"
    fp_b = player.player_fingerprint()
    assert fp_a != fp_b, "player_fingerprint must change when GEMINI_PLAYER_MODEL changes"
finally:
    if old_pm is None:
        os.environ.pop("GEMINI_PLAYER_MODEL", None)
    else:
        os.environ["GEMINI_PLAYER_MODEL"] = old_pm

print("surrogate, exact-DP, fragment-guard & cross-model tests passed")
