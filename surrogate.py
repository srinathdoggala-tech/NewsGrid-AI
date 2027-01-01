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


def fit_map(X, y, prior_var=2.0, max_iter=40, tol=1e-6):
    """Damped Newton-Raphson MAP fit for Bayesian logistic regression w ~ N(0, prior_var * I)."""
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
    cov = _mat_inv(H_final)
    return {"w_map": w, "cov": cov, "n_obs": len(X), "prior_var": prior_var}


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


def mc_score_layout(words, word_tiers, clue_texts, headline_by_wid, w_vec, all_headlines=None, n_mc=200, seed=0):
    """Monte Carlo crossing-aware evaluation for one 8-word layout + tier assignment."""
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
        # Base probs (0% revealed) determine solve order (highest confidence first, matching player.py).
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
        for _ in range(n_mc):
            known = set()
            solved, streak = 0, 0
            for wid in order:
                if streak >= limit:
                    break
                wd = w_by_id[wid]
                cells = cell_map[wid]
                rev = sum(1 for c in cells if c in known) / len(cells)
                if rev > 0.0:
                    _, in_any_hl, t = base_cache[wid]
                    x = extract_features(persona, wd["answer"], wd["topic"], clue_texts[wid], headline_by_wid[wid], t, rev, in_any_headline=in_any_hl)
                    prob = predict_prob(w_vec, x)
                else:
                    prob = base_cache[wid][0]
                if rng.random() < prob:
                    solved += 1
                    streak = 0
                    known.update(cells)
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
        "pred_probs": pred_probs,
    }


def brier_from_rows(X, y, w_vec):
    if not X:
        return None
    return sum((predict_prob(w_vec, x) - yi) ** 2 for x, yi in zip(X, y)) / len(X)


def select_tiers_for_layout(words, pool, w_vec, all_headlines=None, n_mc=150, seed=0):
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
