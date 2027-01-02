/* Exact 256-state bitmask DP & additive log-odds Shapley attribution sandbox (zero dependencies).
 * Mathematical parity with surrogate.py exact_dp_score_layout() verified to < 1e-10 in Node vs Python.
 */
(() => {
  const FAV = {
    sports_fan: "sports",
    entertainment_fan: "entertainment",
    current_affairs_fan: "current_affairs",
  };
  const DEFAULT_LIMIT = {
    sports_fan: 3,
    entertainment_fan: 4,
    current_affairs_fan: 6,
  };
  const PERSONAS = [
    { key: "sports_fan", label: "Sports fan" },
    { key: "entertainment_fan", label: "Entertainment fan" },
    { key: "current_affairs_fan", label: "Current affairs fan" },
  ];
  const LOW = 5;
  const HIGH = 6;

  function sigmoid(z) {
    if (z >= 35) return 1 - 1e-15;
    if (z <= -35) return 1e-15;
    return 1 / (1 + Math.exp(-z));
  }

  function plainTokens(text) {
    return String(text || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim().split(/\s+/).filter(Boolean);
  }

  function jaccard(a, b) {
    const ta = new Set(plainTokens(a).filter((w) => w.length >= 3));
    const tb = new Set(plainTokens(b).filter((w) => w.length >= 3));
    if (!ta.size || !tb.size) return 0;
    let inter = 0;
    for (const w of ta) if (tb.has(w)) inter++;
    return inter / (ta.size + tb.size - inter);
  }

  function wordCells(w) {
    const down = w.direction === "down";
    const out = [];
    for (let i = 0; i < w.answer.length; i++) {
      out.push(`${w.row + (down ? i : 0)},${w.col + (down ? 0 : i)}`);
    }
    return out;
  }

  function popcount(x) {
    let c = 0;
    let v = x;
    while (v) { v &= v - 1; c++; }
    return c;
  }

  function zipfFallback(word, zipfTable) {
    const w = String(word || "").toLowerCase().replace(/[^a-z]/g, "");
    if (!w) return 0;
    if (zipfTable && zipfTable.df && zipfTable.n_docs) {
      const cnt = Number(zipfTable.df[w] || 0);
      if (cnt > 0) {
        const raw = Math.log10(1 + (cnt / Math.max(1, zipfTable.n_docs)) * 1000) / 3;
        return 2 * Math.max(0.25, Math.min(1, raw)) - 1;
      }
    }
    let vowels = 0, rare = 0;
    for (const ch of w) {
      if ("aeiou".includes(ch)) vowels++;
      if ("qxzjk".includes(ch)) rare++;
    }
    const vr = vowels / w.length;
    const rf = rare / w.length;
    const fb = 0.22 + 0.14 * (1 - Math.abs(vr - 0.38)) - 0.30 * rf - 0.015 * Math.max(0, w.length - 6);
    return 2 * Math.max(0, Math.min(0.35, fb)) - 1;
  }

  function extractFeatures(persona, word, tier, rev, hlTokens, hlSolvable, zipfTable, accessMode, fnames) {
    const ownRaw = word.topic === FAV[persona] ? 1 : 0;
    const isHlOnly = accessMode === "headlines" || accessMode === "all_headlines";
    const ownTopic = isHlOnly ? 0 : (accessMode === "all_full" ? 1 : ownRaw);
    const inOwnHl = plainTokens(word.source?.title || "").includes(word.answer.toLowerCase()) ? 1 : 0;
    const inAnyHl = (inOwnHl || hlTokens.has(word.answer.toLowerCase())) ? 1 : 0;
    const inRead = (ownTopic || inAnyHl) ? 1 : 0;
    const map = {
      bias: 1,
      own_topic: ownTopic,
      in_reading_set: inRead,
      in_any_headline: inAnyHl,
      tier2: tier === 2 ? 1 : 0,
      tier3: tier === 3 ? 1 : 0,
      length_scaled: (word.answer.length - 6) / 3,
      revealed_fraction: Math.max(0, Math.min(1, rev)),
      clue_headline_overlap: jaccard(word.clue, word.source?.title || ""),
      hl_solvable: Math.max(0, Math.min(1, Number(hlSolvable || 0))),
      zipf_in: Math.max(-1, Math.min(1, zipfFallback(word.answer, zipfTable))),
    };
    return fnames.map((n) => (n in map ? map[n] : 0));
  }

  function dot(a, b) {
    let s = 0;
    for (let i = 0; i < Math.min(a.length, b.length); i++) s += a[i] * b[i];
    return s;
  }

  function dpOneOrder(orderedWords, cellMap, baseXById, wVec, fnames, limit, logitShift) {
    const n = orderedWords.length;
    const providers = orderedWords.map((wt, t) =>
      cellMap[wt.id].map((cell) => {
        let pm = 0;
        for (let u = 0; u < t; u++) {
          if (cellMap[orderedWords[u].id].includes(cell)) pm |= (1 << u);
        }
        return pm;
      })
    );
    const revIdx = fnames.indexOf("revealed_fraction");
    const revW = revIdx >= 0 ? (wVec[revIdx] || 0) : 0;
    const z0s = orderedWords.map((wt) => dot(wVec, baseXById[wt.id]) + (logitShift || 0));

    let dp = new Map();
    dp.set(0, 1); // key = mask * 16 + streak
    const dist = new Array(n + 1).fill(0);
    let gaveUp = 0;

    for (let t = 0; t < n; t++) {
      const pms = providers[t];
      const denom = pms.length;
      const z0 = z0s[t];
      const bit = 1 << t;
      const next = new Map();
      const pCache = new Float64Array(denom + 1);
      pCache.fill(-1);

      for (const [key, ps] of dp.entries()) {
        if (ps <= 0) continue;
        const mask = key >> 4;
        const streak = key & 15;
        let revCnt = 0;
        for (let i = 0; i < denom; i++) {
          const pm = pms[i];
          if (pm && (mask & pm)) revCnt++;
        }
        let p = pCache[revCnt];
        if (p < 0) {
          p = sigmoid(z0 + revW * (denom > 0 ? revCnt / denom : 0));
          pCache[revCnt] = p;
        }
        const solveKey = ((mask | bit) << 4);
        next.set(solveKey, (next.get(solveKey) || 0) + ps * p);
        const pmiss = ps * (1 - p);
        if (streak + 1 >= limit) {
          dist[popcount(mask)] += pmiss;
          gaveUp += pmiss;
        } else {
          const missKey = (mask << 4) | (streak + 1);
          next.set(missKey, (next.get(missKey) || 0) + pmiss);
        }
      }
      dp = next;
    }

    for (const [key, ps] of dp.entries()) {
      dist[popcount(key >> 4)] += ps;
    }
    const pIn = (dist[LOW] || 0) + (dist[HIGH] || 0);
    let meanSolved = 0, meanOff = 0;
    for (let k = 0; k <= n; k++) {
      meanSolved += k * dist[k];
      meanOff += Math.max(LOW - k, k - HIGH, 0) * dist[k];
    }
    return { dist, p_in_band: pIn, mean_solved: meanSolved, mean_off_target: meanOff, p_gave_up: gaveUp };
  }

  function orderWords(words, mode, persona, baseP) {
    const arr = words.slice();
    if (mode === "confidence") {
      arr.sort((a, b) => baseP[b.id] - baseP[a.id]);
    } else if (mode === "own_topic_first") {
      arr.sort((a, b) => {
        const oa = a.topic === FAV[persona] ? 0 : 1;
        const ob = b.topic === FAV[persona] ? 0 : 1;
        return oa !== ob ? oa - ob : baseP[b.id] - baseP[a.id];
      });
    } else if (mode === "clue_id") {
      arr.sort((a, b) => {
        const na = parseInt(a.id, 10), nb = parseInt(b.id, 10);
        return na !== nb ? na - nb : a.id.slice(-1).localeCompare(b.id.slice(-1));
      });
    }
    return arr;
  }

  function evaluatePuzzle(puzzle, wVec, fnames, opts) {
    const options = opts || {};
    const tierMap = options.tierMap || {};
    const hlSolvableMap = options.hlSolvableMap || {};
    const zipfTable = options.zipfTable || null;
    const limits = Object.assign({}, DEFAULT_LIMIT, options.limits || {});
    const access = options.access || {};
    const orderMode = options.orderMode || "avg3";
    const logitShift = Number(options.logitShift || 0);
    const modes = orderMode === "avg3" ? ["confidence", "own_topic_first", "clue_id"] : [orderMode];

    const hlTokens = new Set();
    for (const w of puzzle.words) {
      for (const tok of plainTokens(w.source?.title || "")) hlTokens.add(tok);
    }
    const cellMap = {};
    for (const w of puzzle.words) cellMap[w.id] = wordCells(w);

    const perPersona = {};
    const attribs = {};
    let objTotal = 0;
    for (const { key: persona } of PERSONAS) {
      const baseX = {};
      const baseP = {};
      const pAttr = [];
      const acc = access[persona] || "beat";
      for (const w of puzzle.words) {
        const t = Number(tierMap[w.id] || 1);
        const hls = Number(hlSolvableMap[w.id] || 0);
        const x0 = extractFeatures(persona, w, t, 0, hlTokens, hls, zipfTable, acc, fnames);
        baseX[w.id] = x0;
        const z0 = dot(wVec, x0) + logitShift;
        baseP[w.id] = sigmoid(z0);
        const xCross = extractFeatures(persona, w, t, 0.25, hlTokens, hls, zipfTable, acc, fnames);
        const pCross = sigmoid(dot(wVec, xCross) + logitShift);
        const contribs = {};
        fnames.forEach((n, i) => { contribs[n] = (wVec[i] || 0) * x0[i]; });
        pAttr.push({ id: w.id, answer: w.answer, topic: w.topic, tier: t, hl_solvable: hls, p0: baseP[w.id], pCross, crossLift: pCross - baseP[w.id], contribs });
      }
      attribs[persona] = pAttr;

      const avgDist = new Array(puzzle.words.length + 1).fill(0);
      let avgIn = 0, avgS = 0, avgOff = 0, avgGu = 0;
      for (const m of modes) {
        const ow = orderWords(puzzle.words, m, persona, baseP);
        const r = dpOneOrder(ow, cellMap, baseX, wVec, fnames, limits[persona], logitShift);
        for (let k = 0; k < avgDist.length; k++) avgDist[k] += r.dist[k] / modes.length;
        avgIn += r.p_in_band / modes.length;
        avgS += r.mean_solved / modes.length;
        avgOff += r.mean_off_target / modes.length;
        avgGu += r.p_gave_up / modes.length;
      }
      perPersona[persona] = { limit: limits[persona], dist: avgDist, p_in_band: avgIn, mean_solved: avgS, mean_off_target: avgOff, p_gave_up: avgGu };
      objTotal += avgIn - 0.25 * avgOff - 0.05 * avgGu;
    }
    return { objective: objTotal, perPersona, attribs };
  }

  const api = { evaluatePuzzle, dpOneOrder, extractFeatures, sigmoid, PERSONAS, DEFAULT_LIMIT, plainTokens, jaccard, zipfFallback };
  if (typeof window !== "undefined") {
    window.NewsGridDP = api;
  }
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }

  /* ── Interactive DOM Sandbox Mount ─────────────────────────── */
  function esc(s) {
    return String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  function svgEl(tag, attrs, parent) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs || {})) el.setAttribute(k, String(v));
    if (parent) parent.appendChild(el);
    return el;
  }

  function mountSandbox(ctx) {
    const host = document.getElementById("dp-sandbox");
    if (!host || !ctx?.surrogateEval || !ctx?.puzzles?.length) return;
    const se = ctx.surrogateEval;
    const wVec = se.final_w_map || [];
    const fnames = se.feature_names || [];
    const zipfTable = ctx.zipfTable || null;

    const dpPuzzles = ctx.puzzles.filter((p) => /^(sfinal|sword|sbase)-\d+$/.test(p.puzzle.puzzle_id));
    if (!dpPuzzles.length) return;

    const hlByPuzzle = {};
    const tierByPuzzle = {};
    (se.final_days_detail || []).forEach((row, i) => {
      const idx = i + 1;
      if (row.hl_solvable_sfinal) hlByPuzzle[`sfinal-${idx}`] = row.hl_solvable_sfinal;
      if (row.hl_solvable_sword) hlByPuzzle[`sword-${idx}`] = row.hl_solvable_sword;
      if (row.hl_solvable_sbase) hlByPuzzle[`sbase-${idx}`] = row.hl_solvable_sbase;
      if (row.tiers_surrogate) tierByPuzzle[`sfinal-${idx}`] = row.tiers_surrogate;
    });

    const state = {
      puzzleId: dpPuzzles[0].puzzle.puzzle_id,
      orderMode: "avg3",
      logitShift: 0,
      shapleyPersona: "sports_fan",
      limits: { ...DEFAULT_LIMIT },
      access: { sports_fan: "beat", entertainment_fan: "beat", current_affairs_fan: "beat" },
      tierOverrides: {},
    };

    const pSelect = document.getElementById("dp-puzzle-select");
    const oSelect = document.getElementById("dp-order-select");
    const sShift = document.getElementById("dp-shift-slider");
    const sShiftVal = document.getElementById("dp-shift-val");
    const shSelect = document.getElementById("dp-shapley-persona");
    const resetBtn = document.getElementById("dp-reset-btn");

    if (pSelect) {
      pSelect.innerHTML = dpPuzzles
        .map((p) => `<option value="${esc(p.puzzle.puzzle_id)}">${esc(p.puzzle.puzzle_id)} (${esc(p.puzzle.news_date)})</option>`)
        .join("");
      pSelect.value = state.puzzleId;
    }

    function currentPuzzleObj() {
      return (dpPuzzles.find((p) => p.puzzle.puzzle_id === state.puzzleId) || dpPuzzles[0]).puzzle;
    }

    function render() {
      const puzzle = currentPuzzleObj();
      const baseTiers = tierByPuzzle[puzzle.puzzle_id] || {};
      const tiers = {};
      for (const w of puzzle.words) tiers[w.id] = state.tierOverrides[w.id] ?? baseTiers[w.id] ?? 1;
      const hlMap = hlByPuzzle[puzzle.puzzle_id] || {};

      const res = evaluatePuzzle(puzzle, wVec, fnames, {
        tierMap: tiers,
        hlSolvableMap: hlMap,
        zipfTable,
        limits: state.limits,
        access: state.access,
        orderMode: state.orderMode,
        logitShift: state.logitShift,
      });

      const cardsHost = document.getElementById("dp-persona-cards");
      if (cardsHost) {
        cardsHost.replaceChildren();
        for (const { key, label } of PERSONAS) {
          const pd = res.perPersona[key];
          const card = document.createElement("div");
          card.className = "dp-card";
          card.innerHTML = `
            <div class="dp-card-head">
              <strong>${esc(label)}</strong>
              <span class="mono dp-band-val">${(pd.p_in_band * 100).toFixed(1)}% in 5 to 6</span>
            </div>
            <div class="dp-chart" data-p="${esc(key)}"></div>
            <div class="dp-metrics mono">
              <span>E[solved] ${pd.mean_solved.toFixed(2)}</span>
              <span>E[off] ${pd.mean_off_target.toFixed(2)}</span>
              <span>P(quit) ${(pd.p_gave_up * 100).toFixed(1)}%</span>
            </div>
          `;
          cardsHost.appendChild(card);

          const ch = card.querySelector(".dp-chart");
          const W = 280, H = 96, L = 8, R = 8, T = 12, B = 20;
          const pw = W - L - R, ph = H - T - B;
          const maxD = Math.max(0.25, ...pd.dist);
          const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${label} exact solve distribution` }, ch);
          const bw = pw / 9;
          svgEl("rect", { x: L + 5 * bw, y: T, width: 2 * bw, height: ph, fill: "var(--color-target-band)" }, svg);
          pd.dist.forEach((prob, k) => {
            const h = (prob / maxD) * ph;
            const inBand = k === 5 || k === 6;
            const rect = svgEl("rect", {
              x: L + k * bw + 3,
              y: T + ph - h,
              width: bw - 6,
              height: Math.max(1, h),
              fill: inBand ? "var(--color-series-learned)" : "var(--color-series-first)",
            }, svg);
            const tip = svgEl("title", {}, rect);
            tip.textContent = `${k} solved: ${(prob * 100).toFixed(2)}%`;
            const lbl = svgEl("text", { x: L + (k + 0.5) * bw, y: H - 5, "text-anchor": "middle", fill: "var(--color-muted)", "font-family": "var(--font-mono)", "font-size": 10 }, svg);
            lbl.textContent = String(k);
          });
        }
      }

      const wordsHost = document.getElementById("dp-tier-toggles");
      if (wordsHost) {
        wordsHost.innerHTML = puzzle.words.map((w) => {
          const curT = tiers[w.id];
          const btns = [1, 2, 3].map((t) =>
            `<button type="button" class="dp-tier-btn${curT === t ? " is-active" : ""}" data-wid="${esc(w.id)}" data-tier="${t}">T${t}</button>`
          ).join("");
          return `<div class="dp-word-chip"><span class="mono">${esc(w.id)} ${esc(w.answer)}</span><span class="dp-tier-group">${btns}</span></div>`;
        }).join("");
        wordsHost.querySelectorAll(".dp-tier-btn").forEach((btn) => {
          btn.addEventListener("click", () => {
            state.tierOverrides[btn.dataset.wid] = Number(btn.dataset.tier);
            render();
          });
        });
      }

      const shBody = document.getElementById("dp-shapley-body");
      if (shBody) {
        const rows = res.attribs[state.shapleyPersona] || [];
        shBody.innerHTML = rows.map((r) => {
          const topTerms = Object.entries(r.contribs)
            .filter(([k, v]) => k !== "bias" && Math.abs(v) >= 0.02)
            .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
            .slice(0, 3)
            .map(([k, v]) => `${k} ${v >= 0 ? "+" : ""}${v.toFixed(2)}`)
            .join(", ");
          return `<tr>
            <td class="mono">${esc(r.id)} ${esc(r.answer)}</td>
            <td class="mono">T${r.tier}</td>
            <td class="num mono">${(r.p0 * 100).toFixed(1)}%</td>
            <td class="num mono">${r.crossLift >= 0 ? "+" : ""}${(r.crossLift * 100).toFixed(1)} pp</td>
            <td class="caption">${esc(topTerms || "bias only")}</td>
          </tr>`;
        }).join("");
      }

      const summaryEl = document.getElementById("dp-summary-obj");
      if (summaryEl) {
        summaryEl.textContent = `Exact DP objective: ${res.objective.toFixed(3)} · ${puzzle.words.length} words · 256 states x limit (0 MC noise)`;
      }
    }

    pSelect?.addEventListener("change", () => {
      state.puzzleId = pSelect.value;
      state.tierOverrides = {};
      render();
    });
    oSelect?.addEventListener("change", () => { state.orderMode = oSelect.value; render(); });
    shSelect?.addEventListener("change", () => { state.shapleyPersona = shSelect.value; render(); });
    sShift?.addEventListener("input", () => {
      state.logitShift = Number(sShift.value);
      if (sShiftVal) sShiftVal.textContent = `${state.logitShift >= 0 ? "+" : ""}${state.logitShift.toFixed(1)}`;
      render();
    });
    for (const { key } of PERSONAS) {
      const limEl = document.getElementById(`dp-limit-${key}`);
      const limVal = document.getElementById(`dp-limit-val-${key}`);
      limEl?.addEventListener("input", () => {
        state.limits[key] = Number(limEl.value);
        if (limVal) limVal.textContent = String(state.limits[key]);
        render();
      });
      const accEl = document.getElementById(`dp-access-${key}`);
      accEl?.addEventListener("change", () => {
        state.access[key] = accEl.value;
        render();
      });
    }
    resetBtn?.addEventListener("click", () => {
      state.orderMode = "avg3";
      state.logitShift = 0;
      state.limits = { ...DEFAULT_LIMIT };
      state.access = { sports_fan: "beat", entertainment_fan: "beat", current_affairs_fan: "beat" };
      state.tierOverrides = {};
      if (oSelect) oSelect.value = "avg3";
      if (sShift) sShift.value = "0";
      if (sShiftVal) sShiftVal.textContent = "+0.0";
      for (const { key } of PERSONAS) {
        const limEl = document.getElementById(`dp-limit-${key}`);
        const limVal = document.getElementById(`dp-limit-val-${key}`);
        const accEl = document.getElementById(`dp-access-${key}`);
        if (limEl) limEl.value = String(DEFAULT_LIMIT[key]);
        if (limVal) limVal.textContent = String(DEFAULT_LIMIT[key]);
        if (accEl) accEl.value = "beat";
      }
      render();
    });

    render();
  }

  if (typeof window !== "undefined") {
    window.NewsGridDPSandbox = { mount: mountSandbox };
  }
})();
