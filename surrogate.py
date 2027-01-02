"""Pure-stdlib Bayesian logistic regression surrogate + Laplace covariance + Thompson sampling + crossing-aware MC.

Zero third-party dependencies (no numpy/scipy). Features predict P(persona solves word | revealed_fraction):
  0 bias, 1 own_topic, 2 in_reading_set, 3 in_any_headline,
  4 tier2, 5 tier3, 6 length_scaled, 7 revealed_fraction, 8 clue_headline_overlap
"""
import math
import random
import re

from check_puzzle import LIMIT
from player import FAVOURITE

FEATURE_NAMES = (
    "bias",
    "own_topic",
    "in_reading_set",
    "in_any_headline",
    "tier2",
    "tier3",
    "length_scaled",
    "revealed_fraction",
    "clue_headline_overlap",
)
DIM = len(FEATURE_NAMES)
LOW, HIGH = 5, 6


def _sigmoid(z):
    if z >= 35.0:
        return 1.0 - 1e-15
    if z <= -35.0:
        return 1e-15
    return 1.0 / (1.0 + math.exp(-z))


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _tokens(text):
    return {w for w in re.sub(r"[^a-z0-9]+", " ", str(text or "").lower()).split() if len(w) >= 3}


def _jaccard(a, b):
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def _mat_inv(mat):
    """Gauss-Jordan matrix inversion with partial pivoting for small symmetric positive-definite matrices."""
    n = len(mat)
    aug = [list(mat[i]) + [1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[piv][col]) < 1e-12:
            raise ValueError("singular matrix")
        if piv != col:
            aug[col], aug[piv] = aug[piv], aug[col]
        div = aug[col][col]
        aug[col] = [v / div for v in aug[col]]
        for r in range(n):
            if r != col:
                f = aug[r][col]
                aug[r] = [aug[r][c] - f * aug[col][c] for c in range(2 * n)]
    return [row[n:] for row in aug]


def _cholesky(mat):
    """Lower-triangular Cholesky factor L with diagonal jitter fallback for PSD covariance."""
    n = len(mat)
    for jitter in (0.0, 1e-8, 1e-6, 1e-4, 1e-2):
        L = [[0.0] * n for _ in range(n)]
        ok = True
        for i in range(n):
            for j in range(i + 1):
                s = mat[i][j] + (jitter if i == j else 0.0) - sum(L[i][k] * L[j][k] for k in range(j))
                if i == j:
                    if s <= 0.0:
                        ok = False
                        break
                    L[i][j] = math.sqrt(s)
                else:
                    L[i][j] = s / L[j][j]
            if not ok:
                break
        if ok:
            return L
    return [[math.sqrt(max(mat[i][i], 1e-6)) if i == j else 0.0 for j in range(n)] for i in range(n)]


def _solve_linear(A, b):
    inv = _mat_inv(A)
    return [_dot(row, b) for row in inv]


def extract_features(persona, answer, topic, clue, headline, tier, revealed_frac, in_own_headline=None, in_any_headline=False, in_reading_set=None):
    """Build deterministic 9-element feature vector for one (persona, word, board_state)."""
    own_topic = 1.0 if topic == FAVOURITE[persona] else 0.0
    if in_own_headline is None:
        in_own_headline = answer.lower() in re.sub(r"[^a-z0-9]+", " ", headline.lower()).split()
    if in_reading_set is None:
        # Own-topic readers read full article body; others see headlines only.
        in_reading_set = 1.0 if (own_topic or in_own_headline or in_any_headline) else 0.0
    else:
        in_reading_set = 1.0 if in_reading_set else 0.0
    any_hl = 1.0 if (in_own_headline or in_any_headline) else 0.0
    return [
        1.0,
        own_topic,
        in_reading_set,
        any_hl,
        1.0 if tier == 2 else 0.0,
        1.0 if tier == 3 else 0.0,
        (len(answer) - 6.0) / 3.0,
        max(0.0, min(1.0, float(revealed_frac))),
        _jaccard(clue, headline),
    ]


def fit_map(X, y, prior_var=2.0, max_iter=40, tol=1e-6, monotonic_tiers=False):
    """Damped Newton-Raphson MAP fit for Bayesian logistic regression w ~ N(0, prior_var * I).

    When monotonic_tiers=True, applies post-hoc projection enforcing tier3 <= tier2 <= 0
    (useful as a small-sample regularization ablation in bench.py).
    """
    if not X:
        cov = [[prior_var if i == j else 0.0 for j in range(DIM)] for i in range(DIM)]
        return {"w_map": [0.0] * DIM, "cov": cov, "n_obs": 0, "prior_var": prior_var}
    lam = 1.0 / prior_var
    w = [0.0] * DIM

    def neg_log_post(wv):
        nll = 0.5 * lam * _dot(wv, wv)
        for xi, yi in zip(X, y):
            p = _sigmoid(_dot(wv, xi))
            nll -= yi * math.log(p) + (1.0 - yi) * math.log(1.0 - p)
        return nll

    cur_loss = neg_log_post(w)
    for _ in range(max_iter):
        g = [lam * w[j] for j in range(DIM)]
        H = [[lam if i == j else 0.0 for j in range(DIM)] for i in range(DIM)]
        for xi, yi in zip(X, y):
            p = _sigmoid(_dot(w, xi))
            diff = p - yi
            wt = p * (1.0 - p)
            for j in range(DIM):
                g[j] += xi[j] * diff
                if wt > 1e-12:
                    row = H[j]
                    xj_wt = xi[j] * wt
                    for k in range(DIM):
                        row[k] += xj_wt * xi[k]
        gnorm = math.sqrt(sum(v * v for v in g))
        if gnorm < tol:
            break
        step = _solve_linear(H, g)
        alpha = 1.0
        while alpha > 1e-4:
            cand = [w[j] - alpha * step[j] for j in range(DIM)]
            cand_loss = neg_log_post(cand)
            if cand_loss <= cur_loss + 1e-10:
                w = cand
                cur_loss = cand_loss
                break
            alpha *= 0.5
        else:
            break

    H_final = [[lam if i == j else 0.0 for j in range(DIM)] for i in range(DIM)]
    for xi in X:
        p = _sigmoid(_dot(w, xi))
        wt = max(p * (1.0 - p), 1e-10)
        for j in range(DIM):
            xj_wt = xi[j] * wt
            for k in range(DIM):
                H_final[j][k] += xj_wt * xi[k]
    if monotonic_tiers:
        # Project tier2 <= 0 and tier3 <= tier2 while preserving MAP covariance approximation.
        w[4] = min(0.0, w[4])
        w[5] = min(w[4], w[5])
    cov = _mat_inv(H_final)
    return {"w_map": w, "cov": cov, "n_obs": len(X), "prior_var": prior_var, "monotonic_tiers": monotonic_tiers}


def predict_prob(w, x):
    return _sigmoid(_dot(w, x))


def sample_weights(model, rng):
    """Thompson sampling draw w ~ N(w_map, cov) via Cholesky factor."""
    L = _cholesky(model["cov"])
    z = [rng.gauss(0.0, 1.0) for _ in range(DIM)]
    return [model["w_map"][i] + sum(L[i][k] * z[k] for k in range(i + 1)) for i in range(DIM)]


def _word_cells(word):
    down = word["direction"] == "down"
    return [(word["row"] + i * down, word["col"] + i * (not down)) for i in range(len(word["answer"]))]


def puzzle_observations(puzzle, word_tiers=None, all_headlines=None):
    """Extract properly censored (X, y) rows from a played puzzle (skipping unreached clues)."""
    words = {w["id"]: w for w in puzzle["words"]}
    hl_tokens = set()
    for h in (all_headlines or [w["source"]["title"] for w in puzzle["words"]]):
        hl_tokens.update(re.sub(r"[^a-z0-9]+", " ", h.lower()).split())
    X, y = [], []
    for play in puzzle.get("plays", []):
        persona = play["persona"]
        known = {}
        for att in play.get("attempts", []):
            wid = att["word"]
            w = words.get(wid)
            if not w:
                continue
            cells = _word_cells(w)
            rev = sum(1 for c in cells if c in known) / len(cells)
            tier = int((word_tiers or {}).get(wid, 1))
            in_any_hl = w["answer"].lower() in hl_tokens
            x = extract_features(
                persona,
                w["answer"],
                w["topic"],
                w["clue"],
                w["source"]["title"],
                tier,
                rev,
                in_any_headline=in_any_hl,
            )
            solved = 1.0 if att["guess"] == w["answer"] else 0.0
            X.append(x)
            y.append(solved)
            if solved:
                for c, ch in zip(cells, w["answer"]):
                    known[c] = ch
    return X, y


def base_rate_brier(y):
    """Brier score of the constant empirical base-rate predictor p_bar = mean(y)."""
    if not y:
        return None
    p = sum(y) / len(y)
    return p * (1.0 - p)


def brier_skill_score(brier, ref_brier):
    """Brier Skill Score: 1 - (brier / ref_brier). Positive means better than reference."""
    if brier is None or ref_brier is None or ref_brier <= 1e-12:
        return None
    return 1.0 - (brier / ref_brier)


def commonness_score(word):
    """Pure-stdlib lexical commonness proxy in [-1, 1] (vowel ratio, length, common English bigrams)."""
    w = re.sub(r"[^a-z]", "", str(word or "").lower())
    if not w:
        return 0.0
    common_bigrams = {
        "th", "he", "in", "er", "an", "re", "on", "at", "en", "nd", "ti", "es", "or", "te", "of",
        "ed", "is", "it", "al", "ar", "st", "to", "nt", "ng", "se", "ha", "as", "ou", "io", "le",
        "ve", "co", "me", "de", "hi", "ri", "ro", "ic", "ne", "ea", "ra", "ce", "li", "ch", "ll",
    }
    rare_letters = set("qxzjk")
    vowel_ratio = sum(1 for ch in w if ch in "aeiou") / len(w)
    bg_total = max(1, len(w) - 1)
    bg_hits = sum(1 for i in range(len(w) - 1) if w[i:i + 2] in common_bigrams) / bg_total
    rare_frac = sum(1 for ch in w if ch in rare_letters) / len(w)
    # Center roughly around 0 for typical 5-7 letter English/Indian-news words
    raw = 1.4 * bg_hits + 0.8 * (1.0 - abs(vowel_ratio - 0.38)) - 1.2 * rare_frac - 0.04 * max(0, len(w) - 6)
    return max(-1.0, min(1.0, raw - 0.85))


def tier_diagnostics(w_map):
    """Inspect whether learned tier weights match expected difficulty order (tier3 <= tier2 <= 0)."""
    t2, t3 = float(w_map[4]), float(w_map[5])
    return {
        "tier2_weight": round(t2, 4),
        "tier3_weight": round(t3, 4),
        "tier2_sign_inverted": t2 > 0.0,
        "tier3_harder_than_tier2": t3 <= t2,
        "strict_monotonic": (t3 <= t2 <= 0.0),
    }


def mc_score_layout(
    words,
    word_tiers,
    clue_texts,
    headline_by_wid,
    w_vec,
    all_headlines=None,
    n_mc=200,
    seed=0,
    pass_mode="two_pass",
    pass1_threshold=0.62,
):
    """Monte Carlo crossing-aware evaluation for one 8-word layout + tier assignment.

    pass_mode="two_pass" mirrors player.py's FIRST/SECOND loop: pass 1 commits only confident words
    (base prob >= pass1_threshold) without burning streak on deferred clues; pass 2 dynamically
    re-orders remaining clues using updated revealed_fraction from crossings.
    """
    rng = random.Random(seed)
    hl_tokens = set()
    for h in (all_headlines or list(headline_by_wid.values())):
        hl_tokens.update(re.sub(r"[^a-z0-9]+", " ", h.lower()).split())
    cell_map = {wd["id"]: _word_cells(wd) for wd in words}
    w_by_id = {wd["id"]: wd for wd in words}

    obj_total = 0.0
    in_band = 0
    off_sum = 0.0
    pred_probs = {}
    for persona, limit in LIMIT.items():
        base_cache = {}
        for wd in words:
            wid = wd["id"]
            t = int(word_tiers.get(wid, 1))
            in_any_hl = wd["answer"].lower() in hl_tokens
            x0 = extract_features(persona, wd["answer"], wd["topic"], clue_texts[wid], headline_by_wid[wid], t, 0.0, in_any_headline=in_any_hl)
            base_cache[wid] = (predict_prob(w_vec, x0), in_any_hl, t)
            pred_probs[f"{persona}|{wid}"] = round(base_cache[wid][0], 4)

        order = sorted(w_by_id, key=lambda wid: base_cache[wid][0], reverse=True)
        p_in = 0
        p_off = 0.0

        def _prob_with_known(wid, known):
            wd = w_by_id[wid]
            cells = cell_map[wid]
            rev = sum(1 for c in cells if c in known) / len(cells)
            if rev > 0.0:
                _, in_any_hl, t = base_cache[wid]
                x = extract_features(persona, wd["answer"], wd["topic"], clue_texts[wid], headline_by_wid[wid], t, rev, in_any_headline=in_any_hl)
                return predict_prob(w_vec, x)
            return base_cache[wid][0]

        for _ in range(n_mc):
            known = set()
            solved, streak = 0, 0
            if pass_mode == "one_pass":
                for wid in order:
                    if streak >= limit:
                        break
                    prob = _prob_with_known(wid, known)
                    if rng.random() < prob:
                        solved += 1
                        streak = 0
                        known.update(cell_map[wid])
                    else:
                        streak += 1
            else:
                remaining = list(order)
                # Pass 1 (FIRST look): answer confident clues only; skip/defer uncertain ones cleanly.
                pass1_ids = [wid for wid in order if base_cache[wid][0] >= pass1_threshold]
                for wid in pass1_ids:
                    if streak >= limit:
                        break
                    remaining.remove(wid)
                    prob = _prob_with_known(wid, known)
                    if rng.random() < prob:
                        solved += 1
                        streak = 0
                        known.update(cell_map[wid])
                    else:
                        streak += 1
                # Pass 2 (SECOND look): dynamically re-rank remaining clues as crossings reveal letters.
                while remaining and streak < limit:
                    best_wid = max(remaining, key=lambda wid: _prob_with_known(wid, known))
                    remaining.remove(best_wid)
                    prob = _prob_with_known(best_wid, known)
                    if rng.random() < prob:
                        solved += 1
                        streak = 0
                        known.update(cell_map[best_wid])
                    else:
                        streak += 1
            if LOW <= solved <= HIGH:
                p_in += 1
            p_off += max(LOW - solved, solved - HIGH, 0)
        in_rate = p_in / n_mc
        mean_off = p_off / n_mc
        in_band += p_in
        off_sum += mean_off
        obj_total += in_rate - 0.25 * mean_off
    return {
        "objective": round(obj_total, 4),
        "in_band_rate": round(in_band / (n_mc * len(LIMIT)), 4),
        "mean_off_target": round(off_sum, 4),
        "pass_mode": pass_mode,
        "pred_probs": pred_probs,
    }


def brier_from_rows(X, y, w_vec):
    if not X:
        return None
    return sum((predict_prob(w_vec, x) - yi) ** 2 for x, yi in zip(X, y)) / len(X)


def _norm_cdf(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def analytic_score_layout(words, word_tiers, clue_texts, headline_by_wid, w_vec, all_headlines=None):
    """Fast Stage-A closed-form Poisson-Binomial normal approximation for screening dozens of 9x9 layouts."""
    hl_tokens = set()
    for h in (all_headlines or list(headline_by_wid.values())):
        hl_tokens.update(re.sub(r"[^a-z0-9]+", " ", h.lower()).split())
    obj_total = 0.0
    for persona in LIMIT:
        probs = []
        for wd in words:
            wid = wd["id"]
            t = int(word_tiers.get(wid, 1))
            in_any_hl = wd["answer"].lower() in hl_tokens
            # Mild average crossing credit for fast Stage-A layout ranking
            x = extract_features(persona, wd["answer"], wd["topic"], clue_texts[wid], headline_by_wid[wid], t, 0.15, in_any_headline=in_any_hl)
            probs.append(predict_prob(w_vec, x))
        mu = sum(probs)
        var = max(0.25, sum(p * (1.0 - p) for p in probs))
        sd = math.sqrt(var)
        p_in = _norm_cdf((HIGH + 0.5 - mu) / sd) - _norm_cdf((LOW - 0.5 - mu) / sd)
        dist = max(LOW - mu, mu - HIGH, 0.0)
        obj_total += p_in - 0.25 * dist
    return round(obj_total, 4)


def rank_layouts_stage_a(candidates_layouts, kinds, pool, w_vec, all_headlines=None, top_k=6):
    """Score candidate layouts analytically (Stage A) and return the top_k diverse layouts for exact MC (Stage B)."""
    scored = []
    seen_sets = set()
    for idx, (mix, lay) in enumerate(candidates_layouts):
        key = frozenset(w["answer"] for w in lay["words"])
        if key in seen_sets:
            continue
        seen_sets.add(key)
        enriched = [{**w, "topic": kinds[w["answer"]].split("/")[0]} for w in lay["words"]]
        t_map = {w["id"]: 1 for w in enriched}
        c_map = {w["id"]: pool[w["answer"]]["clue"] for w in enriched}
        hb = {w["id"]: pool[w["answer"]]["article"]["title"] for w in enriched}
        sc = analytic_score_layout(enriched, t_map, c_map, hb, w_vec, all_headlines=all_headlines)
        scored.append((sc, idx, mix, lay))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [(mix, lay) for _, _, mix, lay in scored[:top_k]]


def select_tiers_for_layout(words, pool, w_vec, all_headlines=None, n_mc=300, seed=0):
    """Greedy coordinate ascent over per-word clue tiers {1,2,3} maximizing crossing-aware objective."""
    headline_by_wid = {wd["id"]: pool[wd["answer"]]["article"]["title"] for wd in words}
    tiers = {wd["id"]: 1 for wd in words}

    def clues_for(t_map):
        out = {}
        for wd in words:
            e = pool[wd["answer"]]
            t_dict = e.get("tiers") or {1: e["clue"]}
            out[wd["id"]] = t_dict.get(t_map[wd["id"]], e["clue"])
        return out

    best = mc_score_layout(words, tiers, clues_for(tiers), headline_by_wid, w_vec, all_headlines, n_mc=n_mc, seed=seed)
    for _ in range(2):
        improved = False
        for wd in words:
            wid = wd["id"]
            avail = sorted((pool[wd["answer"]].get("tiers") or {1: pool[wd["answer"]]["clue"]}).keys())
            if len(avail) <= 1:
                continue
            cur_t = tiers[wid]
            for cand_t in avail:
                if cand_t == cur_t:
                    continue
                tiers[wid] = cand_t
                sc = mc_score_layout(words, tiers, clues_for(tiers), headline_by_wid, w_vec, all_headlines, n_mc=n_mc, seed=seed)
                if sc["objective"] > best["objective"] + 1e-4:
                    best = sc
                    cur_t = cand_t
                    improved = True
            tiers[wid] = cur_t
        if not improved:
            break
    return tiers, clues_for(tiers), best
