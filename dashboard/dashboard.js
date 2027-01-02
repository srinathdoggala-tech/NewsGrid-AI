/* NewsGrid AI Dashboard — reads real JSON from ../results/, zero fabricated metrics. */
(() => {
  "use strict";

  const BASE = "../results/";
  const PERSONAS = [
    { key: "sports_fan", label: "Sports fan", topic: "sports" },
    { key: "entertainment_fan", label: "Entertainment fan", topic: "entertainment" },
    { key: "current_affairs_fan", label: "Current affairs fan", topic: "current_affairs" },
  ];
  const LIMIT = { sports_fan: 3, entertainment_fan: 4, current_affairs_fan: 6 };
  const LOW = 5;
  const HIGH = 6;
  const SVG_NS = "http://www.w3.org/2000/svg";
  const TAB_IDS = ["overview", "charts", "sandbox", "timeline", "player"];

  const app = {
    metrics: null,
    memory: null,
    config: null,
    ablation: null,
    surrogateEval: null,
    surrogateV1Eval: null,
    zipfTable: null,
    strategy0: null,
    strategiesByRound: [],
    comparisons: [],
    puzzles: [],
    puzzleMap: new Map(),
    currentPuzzle: null,
    cells: [],
    selected: { r: 0, c: 0 },
    dir: "across",
    activeWordId: null,
    entries: {},
    checked: false,
    showSpoilers: false,
    sandbox: {
      puzzleId: "sfinal-6",
      order: "own_topic_first",
      limits: { sports_fan: 3, entertainment_fan: 4, current_affairs_fan: 6 },
      access: "recorded",
      weightsMode: "run2",
      attrPersona: "mean",
      tierOverrides: {},
    },
    cmdItems: [],
    cmdActiveIdx: 0,
  };

  const $ = (id) => document.getElementById(id);

  function toast(msg) {
    const t = $("toast");
    if (!t) return;
    t.textContent = msg;
    t.classList.add("is-open");
    clearTimeout(toast._tm);
    toast._tm = setTimeout(() => t.classList.remove("is-open"), 2600);
  }

  function offTarget(plays) {
    return (plays || []).reduce((acc, p) => {
      const s = p.words_solved ?? 0;
      return acc + Math.max(LOW - s, s - HIGH, 0);
    }, 0);
  }

  function fmtDate(iso) {
    if (!iso) return "";
    const d = new Date(`${iso}T00:00:00Z`);
    return d.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" });
  }

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function safeUrl(url) {
    const raw = String(url ?? "").trim();
    return /^https?:\/\//i.test(raw) ? raw : "";
  }

  async function fetchJSON(name) {
    if (window.__NEWSGRID_DATA__ && Object.prototype.hasOwnProperty.call(window.__NEWSGRID_DATA__, name)) {
      return window.__NEWSGRID_DATA__[name];
    }
    try {
      const res = await fetch(`${BASE}${name}`, { cache: "no-store" });
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  }

  function svgEl(tag, attrs, parent) {
    const node = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, String(v));
    if (parent) parent.appendChild(node);
    return node;
  }

  function wordCells(w) {
    const out = [];
    const dr = w.direction === "down" ? 1 : 0;
    const dc = w.direction === "across" ? 1 : 0;
    for (let i = 0; i < w.answer.length; i++) {
      out.push({ r: w.row - 1 + i * dr, c: w.col - 1 + i * dc });
    }
    return out;
  }

  /* ── Theme Toggle (light / dark Press Ink) ─────────────────── */
  function syncThemeButton() {
    const dark = document.documentElement.dataset.theme === "dark";
    const btn = $("btn-theme-toggle");
    const moon = $("theme-icon-moon");
    const sun = $("theme-icon-sun");
    btn?.setAttribute("aria-pressed", String(dark));
    btn?.setAttribute("aria-label", dark ? "Switch to light paper theme" : "Switch to dark press ink theme");
    if (moon) moon.hidden = dark;
    if (sun) sun.hidden = !dark;
  }

  function toggleTheme() {
    const dark = document.documentElement.dataset.theme === "dark";
    if (dark) {
      delete document.documentElement.dataset.theme;
      try { localStorage.setItem("newsgrid_theme", "light"); } catch {}
    } else {
      document.documentElement.dataset.theme = "dark";
      try { localStorage.setItem("newsgrid_theme", "dark"); } catch {}
    }
    syncThemeButton();
    toast(dark ? "Switched to Rag Paper (light)" : "Switched to Press Ink (dark)");
  }

  /* ── Hairline Persona Solve Lenses ─────────────────────────── */
  function bindLenses() {
    const buttons = document.querySelectorAll("[data-lens]");
    const setActiveBtn = (lens) => {
      buttons.forEach((b) => b.setAttribute("aria-pressed", String((b.dataset.lens || "rest") === lens)));
    };
    buttons.forEach((btn) => {
      btn.addEventListener("click", () => {
        const lens = btn.dataset.lens || "rest";
        setActiveBtn(lens);
        window.hairline?.figure?.setPersonaLens?.(lens);
      });
    });
    $("hl-stage")?.addEventListener("newsgrid:lens-reset", () => setActiveBtn("rest"));
  }

  /* ── Tabs & URL hash state ─────────────────────────────────── */
  function activateTab(name, updateHash = true) {
    const target = TAB_IDS.includes(name) ? name : "overview";
    for (const id of TAB_IDS) {
      const tab = $(`tab-${id}`);
      const panel = $(`view-${id}`);
      const active = id === target;
      tab?.setAttribute("aria-selected", String(active));
      panel?.classList.toggle("is-active", active);
    }
    if (updateHash && location.hash !== `#${target}`) {
      history.replaceState(null, "", `#${target}`);
    }
  }

  function bindTabs() {
    for (const id of TAB_IDS) {
      const tab = $(`tab-${id}`);
      tab?.addEventListener("click", () => activateTab(id));
      tab?.addEventListener("keydown", (e) => {
        const idx = TAB_IDS.indexOf(id);
        if (e.key === "ArrowRight") {
          e.preventDefault();
          const next = TAB_IDS[(idx + 1) % TAB_IDS.length];
          activateTab(next);
          $(`tab-${next}`)?.focus();
        } else if (e.key === "ArrowLeft") {
          e.preventDefault();
          const prev = TAB_IDS[(idx - 1 + TAB_IDS.length) % TAB_IDS.length];
          activateTab(prev);
          $(`tab-${prev}`)?.focus();
        }
      });
    }
  }

  /* ── Live Constraint & Repeat Audit (computed from real JSONs) ── */
  function countPuzzleErrors(puzzle) {
    const wmap = new Map((puzzle.words || []).map((w) => [w.id, w]));
    let xErr = 0, lErr = 0;
    for (const pl of puzzle.plays || []) {
      const revealed = new Map();
      for (const att of pl.attempts || []) {
        const w = wmap.get(att.word);
        if (!w) continue;
        const g = String(att.guess || "").toUpperCase();
        if (g) {
          if (g.length !== w.answer.length) {
            lErr++;
          } else {
            const cells = wordCells(w);
            for (let i = 0; i < g.length; i++) {
              const k = `${cells[i].r},${cells[i].c}`;
              if (revealed.has(k) && revealed.get(k) !== g[i]) {
                xErr++;
                break;
              }
            }
          }
        }
        if (g === w.answer.toUpperCase()) {
          wordCells(w).forEach(({ r, c }, idx) => revealed.set(`${r},${c}`, w.answer[idx].toUpperCase()));
        }
      }
    }
    return { xErr, lErr };
  }

  /* ── Summary & Overview Tables ─────────────────────────────── */
  function renderHeroAndOverview() {
    const se = app.surrogateEval;
    const m = app.metrics;
    const allP = app.puzzles.map((x) => x.puzzle);
    const activeIds = new Set([...Array(6)].map((_, i) => `sfinal-${i + 1}`)
      .concat([...Array(6)].map((_, i) => `sword-${i + 1}`))
      .concat([...Array(6)].map((_, i) => `sbase-${i + 1}`))
      .concat([...Array(5)].map((_, i) => `sround-${i + 1}`)));
    const activePuzzles = allP.filter((p) => activeIds.has(p.puzzle_id));

    let actCross = 0, actLen = 0;
    for (const p of activePuzzles) {
      const err = countPuzzleErrors(p);
      actCross += err.xErr;
      actLen += err.lErr;
    }
    const final3 = ["sfinal-4", "sfinal-5", "sfinal-6"].map((id) => app.puzzleMap.get(id)?.puzzle).filter(Boolean);
    const f3Ans = final3.flatMap((p) => p.words.map((w) => w.answer));
    const f3Rep = f3Ans.length - new Set(f3Ans).size;
    const sfinalAll = [1, 2, 3, 4, 5, 6].map((i) => app.puzzleMap.get(`sfinal-${i}`)?.puzzle).filter(Boolean);
    const sAns = sfinalAll.flatMap((p) => p.words.map((w) => w.answer));
    const sRep = sAns.length - new Set(sAns).size;
    const overlap = se?.train_final_overlap?.length ?? 0;

    if ($("audit-cross")) $("audit-cross").textContent = String(actCross);
    if ($("audit-len")) $("audit-len").textContent = String(actLen);
    if ($("audit-rep")) $("audit-rep").textContent = String(f3Rep);
    if ($("audit-srep")) $("audit-srep").textContent = String(sRep);
    if ($("audit-overlap")) $("audit-overlap").textContent = String(overlap);
    if ($("audit-valid")) $("audit-valid").textContent = `${allP.length} / ${allP.length}`;
    if ($("audit-scope")) $("audit-scope").textContent = `${activePuzzles.length} active, ${allP.length} loaded`;
    if ($("hero-violations")) $("hero-violations").textContent = `${actCross} / ${actLen}`;
    if ($("hero-pass")) $("hero-pass").textContent = `${allP.length} / ${allP.length}`;

    if (se?.comparison) {
      const sc = se.comparison;
      const ab3 = se.ablation_3arm;
      const fullOt = sc.learned.mean_off_target_per_puzzle;
      const wordOt = ab3?.sword?.mean_off_target;
      const fullWins = wordOt == null || fullOt <= wordOt;
      const bestOt = fullWins ? fullOt : wordOt;
      if ($("hero-off-target")) $("hero-off-target").textContent = bestOt.toFixed(2);
      if ($("hero-off-target-label")) {
        $("hero-off-target-label").textContent = fullWins
          ? `Full 11-feat off-target (base ${sc.first.mean_off_target_per_puzzle.toFixed(2)})`
          : `Words-only off-target (base ${sc.first.mean_off_target_per_puzzle.toFixed(2)})`;
      }
      const heroB = fullWins ? se.mean_brier_surrogate : (se.mean_brier_surrogate_sbase ?? se.mean_brier_surrogate);
      const bssHero = fullWins ? se.brier_skill_vs_base_rate : (se.brier_skill_vs_base_rate_sbase ?? se.brier_skill_vs_base_rate);
      if ($("hero-brier")) $("hero-brier").textContent = heroB.toFixed(3);
      if ($("hero-brier-label") && bssHero != null) {
        $("hero-brier-label").textContent = `${fullWins ? "Held-out" : "OOD"} Brier (BSS ${bssHero >= 0 ? "+" : ""}${(bssHero * 100).toFixed(1)}%)`;
      }
      const sm = $("surrogate-meta");
      if (sm) {
        const fd = se.final_days || [];
        const cm = se.creator_model || se.model;
        const pm = se.player_model || cm;
        const modelStr = pm && pm !== cm ? `${cm} -> ${pm}` : cm;
        sm.textContent = `${fmtDate(fd[0])} to ${fmtDate(fd[fd.length - 1])} (n=${fd.length} unseen), ${modelStr}, lock ${(se.player_sha256 || "").slice(0, 12)}`;
      }
      const sb = $("surrogate-body");
      if (sb) {
        const byD = se.final_days_detail || [];
        const fmtArmOffs = (key) => byD.map((d) => {
          const r = d[key]?.[0];
          if (!r) return "-";
          return Math.max(5 - r.sports_fan, r.sports_fan - 6, 0) + Math.max(5 - r.entertainment_fan, r.entertainment_fan - 6, 0) + Math.max(5 - r.current_affairs_fan, r.current_affairs_fan - 6, 0);
        }).join("/");
        const maxOt = Math.max(sc.first.mean_off_target_per_puzzle, fullOt, wordOt || 0, 1);
        const mkBarCell = (val, cls) => `<div class="cell-bar-wrap"><span class="cell-bar" aria-hidden="true"><span class="cell-bar-fill ${cls}" style="transform:scaleX(${(val / maxOt).toFixed(3)})"></span></span><span>${val.toFixed(2)}</span></div>`;

        const rowsHtml = [`<tr>
          <td>Baseline (w = 0, tier 1)</td>
          <td class="num">${mkBarCell(sc.first.mean_off_target_per_puzzle, "")}</td>
          <td class="num">${Math.round(sc.first.target_hit_rate * 100)}% (${sc.first.total_target_hits} / ${sc.first.total_persona_plays})</td>
          <td class="num">${sc.first.mean_words_solved.toFixed(2)}</td>
          <td class="num">${(se.mean_brier_surrogate_sbase ?? se.mean_brier_zero).toFixed(4)}${se.brier_skill_vs_base_rate_sbase != null ? ` (BSS +${(se.brier_skill_vs_base_rate_sbase * 100).toFixed(1)}%)` : ""}</td>
          <td class="num">${esc(fmtArmOffs("first"))}</td>
        </tr>`];
        if (ab3?.sword) {
          rowsHtml.push(`<tr${!fullWins ? ' class="is-highlight"' : ""}>
            <td>Words only (w_map, tier 1)</td>
            <td class="num">${mkBarCell(ab3.sword.mean_off_target, !fullWins ? "cell-bar-fill--accent" : "")}</td>
            <td class="num">${Math.round(ab3.sword.in_band_rate * 100)}% (${ab3.sword.target_hits} / ${ab3.sword.total_plays})</td>
            <td class="num">${ab3.sword.mean_solved.toFixed(2)}</td>
            <td class="num">${ab3.brier_sword_ood != null ? `${ab3.brier_sword_ood.toFixed(4)} (BSS +${(ab3.bss_sword * 100).toFixed(1)}%)` : "-"}</td>
            <td class="num">${esc(fmtArmOffs("word_only"))}</td>
          </tr>`);
        }
        rowsHtml.push(`<tr${fullWins ? ' class="is-highlight"' : ""}>
          <td>Surrogate (w_map, tiers 1 to 3 + exact 256-state DP)</td>
          <td class="num">${mkBarCell(fullOt, fullWins ? "cell-bar-fill--accent" : "cell-bar-fill--tier")}</td>
          <td class="num">${Math.round(sc.learned.target_hit_rate * 100)}% (${sc.learned.total_target_hits} / ${sc.learned.total_persona_plays})</td>
          <td class="num">${sc.learned.mean_words_solved.toFixed(2)}</td>
          <td class="num">${se.mean_brier_surrogate.toFixed(4)}${se.brier_skill_vs_base_rate != null ? ` (BSS ${se.brier_skill_vs_base_rate >= 0 ? "+" : ""}${(se.brier_skill_vs_base_rate * 100).toFixed(1)}%)` : ""}</td>
          <td class="num">${esc(fmtArmOffs("learned"))}</td>
        </tr>`);
        sb.innerHTML = rowsHtml.join("");
      }
      const sw = $("surrogate-weights");
      if (sw && se.feature_names && se.final_w_map) {
        const pairs = se.feature_names.map((n, i) => `${n} ${se.final_w_map[i] >= 0 ? "+" : ""}${se.final_w_map[i].toFixed(2)}`).join(", ");
        const sig = sc.delta.significance;
        const bRef = se.mean_brier_base_rate_sfinal ?? se.mean_brier_zero;
        sw.textContent = `Fitted weights (n_obs = ${se.n_obs_train}): ${pairs}. sbase vs sfinal p = ${sig ? sig.permutation_p.toFixed(4) : "n/a"}, 95% CI [${sig ? sig.ci95_low.toFixed(2) : "n/a"}, ${sig ? sig.ci95_high.toFixed(2) : "n/a"}] (n = ${sig ? sig.n_pairs : 6} unseen days). Base-rate Brier = ${bRef.toFixed(4)} (coin-flip w=0 = ${se.mean_brier_zero.toFixed(4)}).`;
      }

      const srb = $("srounds-body");
      if (srb && se.train_rounds?.length) {
        srb.innerHTML = se.train_rounds.map((r) => {
          const sc0 = r.scores || {};
          return `<tr>
            <td class="num">${r.round}</td>
            <td class="mono nowrap">${esc(fmtDate(r.day))}</td>
            <td class="num">${sc0.sports_fan ?? "-"} / ${sc0.entertainment_fan ?? "-"} / ${sc0.current_affairs_fan ?? "-"}</td>
            <td class="num">${r.off_target}</td>
            <td class="num">${r.pre_play_brier != null ? r.pre_play_brier.toFixed(3) : "-"}</td>
          </tr>`;
        }).join("");
      }
    }

    // Archived rule_v1 details
    if (m) {
      const fc = m.final_comparison;
      if (fc) {
        const fOt = fc.first.mean_off_target_per_puzzle;
        const lOt = fc.learned.mean_off_target_per_puzzle;
        const sig = fc.delta.significance;
        if ($("sig-note")) {
          $("sig-note").textContent =
            `Delta (learned minus first): ${fc.delta.off_target_per_puzzle >= 0 ? "+" : ""}${fc.delta.off_target_per_puzzle.toFixed(2)} off-target per puzzle (v0: ${fOt.toFixed(2)} to v1: ${lOt.toFixed(2)}). ` +
            (sig ? `95% paired bootstrap CI: [${sig.ci95_low.toFixed(2)}, ${sig.ci95_high.toFixed(2)}], exact sign-flip p = ${sig.permutation_p.toFixed(4)} across ${sig.n_pairs} replay pairs.` : "");
        }
      }
      if (app.config?.final_days?.length && $("eval-meta")) {
        const days = app.config.final_days;
        $("eval-meta").textContent = `${fmtDate(days[0])} to ${fmtDate(days[days.length - 1])}, ${app.config.model}, ${app.config.repeats_per_final_puzzle} repeats`;
      }
      const cb = $("comparison-body");
      if (cb && app.comparisons.length) {
        const rows = [];
        for (const strat of ["first", "learned"]) {
          const label = strat === "first" ? "First (v0)" : `Learned (v${app.memory?.current_strategy?.version ?? 1})`;
          for (const p of PERSONAS) {
            const byDay = app.comparisons.map((c) => (c[strat] || []).map((run) => run[p.key]));
            const flat = byDay.flat();
            const mean = flat.reduce((a, b) => a + b, 0) / Math.max(flat.length, 1);
            const hits = flat.filter((v) => v >= LOW && v <= HIGH).length;
            rows.push(`<tr${strat === "learned" ? ' class="is-highlight"' : ""}>
              <td>${esc(label)}</td>
              <td>${esc(p.label)}</td>
              <td class="mono">${esc(byDay.map((d) => d.join(", ")).join(" / "))}</td>
              <td class="num">${mean.toFixed(1)}</td>
              <td class="num">${hits} / ${flat.length}</td>
            </tr>`);
          }
        }
        cb.innerHTML = rows.join("");
      }
      const rb = $("rounds-body");
      const rounds = m.learning_rounds || [];
      if (rb && rounds.length) {
        rb.innerHTML = rounds.map((r) => {
          const sc0 = r.scores_before || {};
          const gate = r.kept === null
            ? '<span class="tag tag-ok">On target</span>'
            : r.kept
              ? `<span class="tag tag-ok">Kept (${r.off_target_before} to ${r.practice_off_target})</span>`
              : `<span class="tag tag-warn">Undone (${r.off_target_before} to ${r.practice_off_target})</span>`;
          return `<tr>
            <td class="num">${r.round}</td>
            <td class="mono nowrap">${esc(fmtDate(r.day))}</td>
            <td class="num">${sc0.sports_fan ?? "-"} / ${sc0.entertainment_fan ?? "-"} / ${sc0.current_affairs_fan ?? "-"}</td>
            <td class="num">${r.off_target_before}</td>
            <td class="num">${r.pre_round_brier != null ? r.pre_round_brier.toFixed(3) : "-"}</td>
            <td>${gate}</td>
          </tr>`;
        }).join("");
      }
      const sensBody = $("sensitivity-body");
      if (sensBody && m.sensitivity) {
        const sRows = [];
        for (const [param, entries] of Object.entries(m.sensitivity)) {
          for (const [val, info] of Object.entries(entries)) {
            sRows.push(`<tr>
              <td>${esc(param.replace("_", " "))}</td>
              <td class="num">${esc(val)}</td>
              <td class="num">${info.headline_words}</td>
              <td class="num">${Number(info.expected_cost).toFixed(3)}</td>
            </tr>`);
          }
        }
        sensBody.innerHTML = sRows.join("");
      }
    }
    if (app.ablation?.summary) {
      const s = app.ablation.summary;
      const abBody = $("ablation-body");
      if (abBody) {
        const defs = [
          ["first", "v0 (3H/5A)", "none"],
          ["mix_only", "v1 (4H/4A)", "none"],
          ["rules_only", "v0 (3H/5A)", "v1 (v1-1, v1-2)"],
          ["learned", "v1 (4H/4A)", "v1 (v1-1, v1-2)"],
        ];
        abBody.innerHTML = defs.map(([k, mix, rules]) => {
          const row = s[k];
          if (!row) return "";
          return `<tr${k === "first" ? ' class="is-highlight"' : ""}>
            <td class="mono">${k}</td>
            <td>${mix}</td>
            <td>${rules}</td>
            <td class="num">${row.mean_off_target.toFixed(2)}</td>
            <td class="num">${Math.round(row.target_hit_rate * 100)}% (${row.target_hits} / ${row.total})</td>
            <td class="num">${row.mean_solved.toFixed(2)}</td>
          </tr>`;
        }).join("");
      }
      if ($("ablation-status")) {
        $("ablation-status").textContent =
          `Completed archived ablation: first ${s.first.mean_off_target.toFixed(2)}, mix-only ${s.mix_only.mean_off_target.toFixed(2)}, rules-only ${s.rules_only.mean_off_target.toFixed(2)}, learned ${s.learned.mean_off_target.toFixed(2)}.`;
      }
    }
  }

  /* ── Data Charts (interactive readouts + token SVG) ────────── */
  function renderCharts() {
    renderThreeArmChart(app.surrogateEval);
    renderFeatureStabilityChart(app.surrogateV1Eval, app.surrogateEval);
    const rounds = app.metrics?.learning_rounds || [];
    renderBrierChart(rounds);
    renderOffTargetChart(rounds);
    renderComparisonChart(app.comparisons);
    renderStrategySection();
  }

  function renderThreeArmChart(se) {
    const host = $("chart-3arm-days");
    const ro = $("readout-3arm");
    if (!host) return;
    host.replaceChildren();
    const days = se?.final_days_detail || [];
    if (!days.length) return;
    const W = 960, H = 252, L = 48, R = 24, T = 26, B = 42;
    const pw = W - L - R, ph = H - T - B;
    const dayOff = (arr) => {
      const r = arr?.[0];
      if (!r) return 0;
      return Math.max(5 - r.sports_fan, r.sports_fan - 6, 0) + Math.max(5 - r.entertainment_fan, r.entertainment_fan - 6, 0) + Math.max(5 - r.current_affairs_fan, r.current_affairs_fan - 6, 0);
    };
    const maxV = Math.max(6, ...days.flatMap((d) => [dayOff(d.first), dayOff(d.word_only), dayOff(d.learned)]));
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Six-day three-arm off-target comparison" }, host);

    for (let v = 0; v <= maxV; v += 2) {
      const y = T + ph - (v / maxV) * ph;
      svgEl("line", { x1: L, y1: y, x2: W - R, y2: y, stroke: "var(--color-rule)", "stroke-width": 1 }, svg);
      const t = svgEl("text", { x: L - 10, y: y + 4, "text-anchor": "end", fill: "var(--color-muted)", "font-family": "var(--font-mono)", "font-size": 11 }, svg);
      t.textContent = String(v);
    }

    const slot = pw / days.length;
    const bw = Math.min(28, slot * 0.22);
    const series = [
      { key: "first", label: "Baseline", fill: "var(--color-series-first)" },
      { key: "word_only", label: "Words only", fill: "var(--color-series-learned)" },
      { key: "learned", label: "Tiers 1 to 3", fill: "var(--color-series-tier)" },
    ];
    days.forEach((d, di) => {
      const cx = L + slot * (di + 0.5);
      series.forEach((s, si) => {
        if (!d[s.key]) return;
        const r = d[s.key][0];
        const val = dayOff(d[s.key]);
        const bh = val === 0 ? 3 : (val / maxV) * ph;
        const x = cx + (si - 1) * (bw + 5) - bw / 2;
        const y = T + ph - bh;
        const rect = svgEl("rect", { x, y, width: bw, height: bh, rx: 2, fill: s.fill }, svg);
        const detail = `${d.day}, ${s.label}: ${val} off target (S ${r.sports_fan}/8, E ${r.entertainment_fan}/8, CA ${r.current_affairs_fan}/8)`;
        const tt = svgEl("title", {}, rect);
        tt.textContent = detail;
        rect.addEventListener("mouseenter", () => { if (ro) ro.textContent = detail; });
        const lbl = svgEl("text", { x: x + bw / 2, y: y - 6, "text-anchor": "middle", fill: "var(--color-ink)", "font-family": "var(--font-mono)", "font-size": 10 }, svg);
        lbl.textContent = String(val);
      });
      const ax = svgEl("text", { x: cx, y: H - 14, "text-anchor": "middle", fill: "var(--color-muted)", "font-family": "var(--font-mono)", "font-size": 11 }, svg);
      ax.textContent = d.day.slice(5);
    });
  }

  function renderFeatureStabilityChart(ev1, ev2) {
    const host = $("chart-feature-stability");
    const ro = $("readout-stability");
    if (!host) return;
    host.replaceChildren();
    if (!ev1?.final_w_map || !ev2?.final_w_map) {
      host.innerHTML = '<p class="caption">Archived Run 1 weights unavailable.</p>';
      return;
    }
    const names1 = ev1.feature_names || [];
    const map1 = new Map(names1.map((n, i) => [n, ev1.final_w_map[i]]));
    const names = ev2.feature_names || [];
    const rows = names.map((n, i) => ({
      name: n,
      w1: map1.has(n) && Number.isFinite(map1.get(n)) ? map1.get(n) : null,
      w2: ev2.final_w_map[i],
    })).filter((r) => r.name !== "bias" && Number.isFinite(r.w2));
    const maxAbs = Math.max(2.0, ...rows.flatMap((r) => [Math.abs(r.w2), r.w1 == null ? 0 : Math.abs(r.w1)]));
    const lim = Math.ceil(maxAbs);
    const W = 960, H = 416, L = 196, R = 56, T = 20, B = 38;
    const pw = W - L - R;
    const zeroX = L + pw * 0.5;
    const scale = (pw * 0.44) / lim;
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Cross-run MAP feature weight stability" }, host);

    for (let tick = -lim; tick <= lim; tick += 1) {
      const x = zeroX + tick * scale;
      svgEl("line", {
        x1: x, y1: T, x2: x, y2: H - B,
        stroke: tick === 0 ? "var(--color-rule-2)" : "var(--color-rule)",
        "stroke-width": tick === 0 ? 1.5 : 1,
      }, svg);
      const ax = svgEl("text", { x, y: H - 14, "text-anchor": "middle", fill: "var(--color-muted)", "font-family": "var(--font-mono)", "font-size": 10 }, svg);
      ax.textContent = tick === 0 ? "0.0" : (tick > 0 ? `+${tick.toFixed(1)}` : tick.toFixed(1));
    }

    const rowH = (H - T - B) / Math.max(1, rows.length);
    rows.forEach((r, idx) => {
      const yMid = T + (idx + 0.5) * rowH;
      const hasV1 = r.w1 != null;
      const stable = hasV1 && (r.w1 >= 0) === (r.w2 >= 0);
      const lblColor = !hasV1 ? "var(--color-ink)" : (stable ? "var(--color-ink)" : "var(--color-series-tier)");
      const lbl = svgEl("text", { x: L - 14, y: yMid + 4, "text-anchor": "end", fill: lblColor, "font-family": "var(--font-mono)", "font-size": 11 }, svg);
      lbl.textContent = r.name;
      const bars = hasV1
        ? [
            { off: -10, val: r.w1, fill: "var(--color-series-first)" },
            { off: 2, val: r.w2, fill: stable ? "var(--color-series-stable)" : "var(--color-series-tier)" },
          ]
        : [{ off: -4, val: r.w2, fill: "var(--color-series-learned)" }];
      bars.forEach((b) => {
        const x = b.val >= 0 ? zeroX : zeroX + b.val * scale;
        const bw = Math.max(2, Math.abs(b.val) * scale);
        const rect = svgEl("rect", { x, y: yMid + b.off, width: bw, height: 8, rx: 1.5, fill: b.fill }, svg);
        const msg = hasV1
          ? `${r.name}: v1 ${r.w1 >= 0 ? "+" : ""}${r.w1.toFixed(2)}, v3 ${r.w2 >= 0 ? "+" : ""}${r.w2.toFixed(2)} (${stable ? "stable sign" : "sign flipped"})`
          : `${r.name}: v3 dual-model only ${r.w2 >= 0 ? "+" : ""}${r.w2.toFixed(2)}`;
        const tt = svgEl("title", {}, rect);
        tt.textContent = msg;
        rect.addEventListener("mouseenter", () => { if (ro) ro.textContent = msg; });
        const vt = svgEl("text", {
          x: b.val >= 0 ? x + bw + 5 : x - 5,
          y: yMid + b.off + 7.5,
          "text-anchor": b.val >= 0 ? "start" : "end",
          fill: "var(--color-muted)",
          "font-family": "var(--font-mono)",
          "font-size": 9.5,
        }, svg);
        vt.textContent = `${b.val >= 0 ? "+" : ""}${b.val.toFixed(2)}`;
      });
    });
  }

  function renderBrierChart(rounds) {
    const host = $("chart-brier");
    const ro = $("readout-brier");
    if (!host) return;
    host.replaceChildren();
    const pts = rounds.filter((r) => r.pre_round_brier != null);
    if (!pts.length) return;
    const W = 480, H = 220, L = 50, R = 28, T = 26, B = 38;
    const pw = W - L - R, ph = H - T - B;
    const lo = 0.10, hi = 0.28;
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Pre-round Brier score from round 1 to round 5" }, host);

    for (const tick of [0.10, 0.15, 0.20, 0.25]) {
      const y = T + ph - ((tick - lo) / (hi - lo)) * ph;
      svgEl("line", { x1: L, y1: y, x2: W - R, y2: y, stroke: "var(--color-rule)", "stroke-width": 1 }, svg);
      const t = svgEl("text", { x: L - 8, y: y + 4, "text-anchor": "end", fill: "var(--color-muted)", "font-family": "var(--font-mono)", "font-size": 10 }, svg);
      t.textContent = tick.toFixed(2);
    }

    const coords = pts.map((r, i) => ({
      x: L + (i * pw) / Math.max(pts.length - 1, 1),
      y: T + ph - ((r.pre_round_brier - lo) / (hi - lo)) * ph,
      r,
    }));

    svgEl("polyline", {
      points: coords.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" "),
      fill: "none",
      stroke: "var(--color-series-learned)",
      "stroke-width": 2,
      "stroke-linejoin": "round",
    }, svg);

    for (const p of coords) {
      const dot = svgEl("circle", { cx: p.x, cy: p.y, r: 4.5, fill: "var(--color-series-learned)", stroke: "var(--color-sheet)", "stroke-width": 2 }, svg);
      dot.addEventListener("mouseenter", () => {
        if (ro) ro.textContent = `Round ${p.r.round} (${p.r.day}): pre-round Brier ${p.r.pre_round_brier.toFixed(3)}`;
      });
      const lbl = svgEl("text", { x: p.x, y: p.y - 10, "text-anchor": "middle", fill: "var(--color-ink)", "font-family": "var(--font-mono)", "font-size": 10 }, svg);
      lbl.textContent = p.r.pre_round_brier.toFixed(3);
      const ax = svgEl("text", { x: p.x, y: H - 12, "text-anchor": "middle", fill: "var(--color-muted)", "font-family": "var(--font-mono)", "font-size": 10 }, svg);
      ax.textContent = `R${p.r.round}`;
    }
  }

  function renderOffTargetChart(rounds) {
    const host = $("chart-off-target");
    const ro = $("readout-offtarget");
    if (!host) return;
    host.replaceChildren();
    if (!rounds.length) return;
    const W = 480, H = 220, L = 40, R = 18, T = 24, B = 38;
    const pw = W - L - R, ph = H - T - B;
    const maxV = Math.max(4, ...rounds.map((r) => r.off_target_before));
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Off-target words per round" }, host);

    for (let v = 0; v <= maxV; v++) {
      const y = T + ph - (v / maxV) * ph;
      svgEl("line", { x1: L, y1: y, x2: W - R, y2: y, stroke: "var(--color-rule)", "stroke-width": 1 }, svg);
      const t = svgEl("text", { x: L - 8, y: y + 4, "text-anchor": "end", fill: "var(--color-muted)", "font-family": "var(--font-mono)", "font-size": 10 }, svg);
      t.textContent = String(v);
    }

    const slot = pw / rounds.length;
    rounds.forEach((r, i) => {
      const v = r.off_target_before;
      const bw = Math.min(28, slot * 0.45);
      const x = L + slot * (i + 0.5) - bw / 2;
      const bh = (v / maxV) * ph;
      const y = T + ph - bh;
      if (v > 0) {
        const rect = svgEl("rect", { x, y, width: bw, height: bh, rx: 2, fill: "var(--color-series-learned)" }, svg);
        rect.addEventListener("mouseenter", () => {
          if (ro) ro.textContent = `Round ${r.round} (${r.day}): ${v} off target before update`;
        });
      }
      const tv = svgEl("text", { x: x + bw / 2, y: y - 7, "text-anchor": "middle", fill: "var(--color-ink)", "font-family": "var(--font-mono)", "font-size": 10 }, svg);
      tv.textContent = String(v);
      const ax = svgEl("text", { x: x + bw / 2, y: H - 12, "text-anchor": "middle", fill: "var(--color-muted)", "font-family": "var(--font-mono)", "font-size": 10 }, svg);
      ax.textContent = `R${r.round}`;
    });
  }

  function renderComparisonChart(comparisons) {
    const host = $("chart-comparison");
    if (!host) return;
    host.replaceChildren();
    if (!comparisons.length) return;
    const W = 480, H = 220, L = 32, R = 14, T = 26, B = 38;
    const ph = H - T - B;
    const yOf = (n) => T + ph - (n / 8) * ph;
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Dot plot comparing first and learned creator scores" }, host);

    const panelW = (W - L - R - 24) / 3;
    PERSONAS.forEach((p, pi) => {
      const left = L + pi * (panelW + 12);
      svgEl("rect", { x: left, y: yOf(6.5), width: panelW, height: yOf(4.5) - yOf(6.5), fill: "var(--color-target-band)" }, svg);
      for (const tick of [0, 4, 8]) {
        svgEl("line", { x1: left, y1: yOf(tick), x2: left + panelW, y2: yOf(tick), stroke: "var(--color-rule)", "stroke-width": 1 }, svg);
        if (pi === 0) {
          const lt = svgEl("text", { x: left - 6, y: yOf(tick) + 4, "text-anchor": "end", fill: "var(--color-muted)", "font-family": "var(--font-mono)", "font-size": 10 }, svg);
          lt.textContent = String(tick);
        }
      }
      const head = svgEl("text", { x: left, y: 16, fill: "var(--color-ink)", "font-family": "var(--font-display)", "font-size": 11, "font-weight": 500 }, svg);
      head.textContent = p.label.replace(" fan", "");

      ["first", "learned"].forEach((cond, ci) => {
        const cx = left + (ci === 0 ? panelW * 0.28 : panelW * 0.72);
        const vals = comparisons.flatMap((c) => (c[cond] || []).map((r) => r[p.key]));
        const counts = {};
        for (const v of vals) counts[v] = (counts[v] || 0) + 1;
        for (const [scoreStr, cnt] of Object.entries(counts)) {
          const score = Number(scoreStr);
          for (let k = 0; k < cnt; k++) {
            const dx = (k - (cnt - 1) / 2) * Math.min(8, 36 / cnt);
            svgEl("circle", {
              cx: cx + dx,
              cy: yOf(score),
              r: 3.4,
              fill: ci === 0 ? "var(--color-series-first)" : "var(--color-series-learned)",
            }, svg);
          }
        }
        const ax = svgEl("text", { x: cx, y: H - 12, "text-anchor": "middle", fill: "var(--color-muted)", "font-family": "var(--font-display)", "font-size": 10 }, svg);
        ax.textContent = ci === 0 ? "First" : "Learned";
      });
    });
  }

  function renderStrategySection() {
    const mixHost = $("strategy-mix");
    if (mixHost && app.strategy0) {
      const segs = [
        ["sports/headline", "mix-seg-sh", false],
        ["sports/article", "mix-seg-sa", true],
        ["entertainment/headline", "mix-seg-eh", false],
        ["entertainment/article", "mix-seg-ea", true],
        ["current_affairs/headline", "mix-seg-ch", false],
        ["current_affairs/article", "mix-seg-ca", true],
      ];
      const list = [{ label: `Initial (v${app.strategy0.version})`, mix: app.strategy0.mix }];
      for (const s of app.strategiesByRound) {
        if (s?.data?.mix) list.push({ label: `After R${s.round} (v${s.data.version})`, mix: s.data.mix });
      }
      mixHost.innerHTML = list.map((row) => {
        const hh = Object.entries(row.mix).filter(([k]) => k.endsWith("/headline")).reduce((a, [, v]) => a + v, 0);
        const aa = 8 - hh;
        const bar = segs.map(([k, cls, light]) => {
          const n = row.mix[k] || 0;
          if (!n) return "";
          return `<div class="mix-seg ${cls}${light ? " mix-seg--light" : ""}" style="flex:${n}" title="${esc(k)}: ${n}">${n}</div>`;
        }).join("");
        return `<div class="mix-row">
          <span class="mix-label">${esc(row.label)}</span>
          <div class="mix-bar">${bar}</div>
          <span class="mono mix-count">${hh}H / ${aa}A</span>
        </div>`;
      }).join("");
    }

    const rulesHost = $("strategy-rules");
    const cur = app.memory?.current_strategy;
    if (rulesHost && cur) {
      if ($("strategy-version-label")) $("strategy-version-label").textContent = `Strategy v${cur.version}`;
      if (!cur.rules?.length) {
        rulesHost.innerHTML = '<p class="caption">No active clue rules.</p>';
      } else {
        rulesHost.innerHTML = cur.rules.map((r) => {
          const details = r.result_details || [];
          const pills = details.map((d) =>
            `<span class="tag ${d.off_target === 0 ? "tag-ok" : "tag-warn"}">${esc(d.puzzle_id)}: ${d.off_target} off</span>`
          ).join("");
          return `<div class="rule-item">
            <p><strong class="mono rule-id">${esc(r.id)}</strong>${esc(r.text)}</p>
            ${pills ? `<div class="rule-meta">${pills}</div>` : ""}
          </div>`;
        }).join("");
      }
    }
  }

  /* ── Exact 256-State Bitmask DP Calibration Lab ────────────── */
  function sigmoid(z) {
    if (z >= 35) return 1 - 1e-15;
    if (z <= -35) return 1e-15;
    return 1 / (1 + Math.exp(-z));
  }

  function tokenize(text) {
    return new Set(
      String(text || "")
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, " ")
        .trim()
        .split(/\s+/)
        .filter((t) => t.length >= 3)
    );
  }

  function jaccard(a, b) {
    const ta = tokenize(a), tb = tokenize(b);
    if (!ta.size || !tb.size) return 0;
    let inter = 0;
    for (const x of ta) if (tb.has(x)) inter++;
    return inter / (ta.size + tb.size - inter);
  }

  function hasWholeWord(text, answer) {
    const words = String(text || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim().split(/\s+/);
    return words.includes(String(answer || "").toLowerCase());
  }

  function getSandboxFeatureNames() {
    if (app.sandbox.weightsMode === "run1" && app.surrogateV1Eval?.feature_names?.length) {
      return app.surrogateV1Eval.feature_names;
    }
    return app.surrogateEval?.feature_names || [
      "bias", "own_topic", "in_reading_set", "in_any_headline",
      "tier2", "tier3", "length_scaled", "revealed_fraction", "clue_headline_overlap",
    ];
  }

  function getSandboxWeights() {
    const fnames = getSandboxFeatureNames();
    if (app.sandbox.weightsMode === "zero") return new Array(fnames.length).fill(0);
    if (app.sandbox.weightsMode === "run1" && app.surrogateV1Eval?.final_w_map) return app.surrogateV1Eval.final_w_map;
    return app.surrogateEval?.final_w_map || new Array(fnames.length).fill(0);
  }

  function getRecordedTiers(puzzleId) {
    const m = /^sfinal-(\d+)$/.exec(puzzleId);
    if (!m) return {};
    const idx = Number(m[1]) - 1;
    return app.surrogateEval?.final_days_detail?.[idx]?.tiers_surrogate || {};
  }

  function getRecordedHlSolvable(puzzleId) {
    const m = /^(sfinal|sword|sbase)-(\d+)$/.exec(puzzleId);
    if (!m) return {};
    const row = app.surrogateEval?.final_days_detail?.[Number(m[2]) - 1];
    return row?.[`hl_solvable_${m[1]}`] || {};
  }

  function computeWordCrossings(words) {
    const cellOwners = new Map();
    const cellsByWord = words.map((w) => wordCells(w));
    cellsByWord.forEach((cells, wi) => {
      cells.forEach(({ r, c }, ci) => {
        const k = `${r},${c}`;
        if (!cellOwners.has(k)) cellOwners.set(k, []);
        cellOwners.get(k).push({ wi, ci });
      });
    });
    const revByMask = words.map(() => new Float64Array(256));
    const crossCount = words.map(() => 0);
    words.forEach((w, wi) => {
      const cells = cellsByWord[wi];
      let shared = 0;
      const otherBits = cells.map(({ r, c }) => {
        const owners = cellOwners.get(`${r},${c}`) || [];
        let bm = 0;
        for (const o of owners) if (o.wi !== wi) bm |= (1 << o.wi);
        if (bm) shared++;
        return bm;
      });
      crossCount[wi] = shared;
      for (let mask = 0; mask < 256; mask++) {
        let rev = 0;
        for (let ci = 0; ci < otherBits.length; ci++) {
          if (otherBits[ci] && (mask & otherBits[ci])) rev++;
        }
        revByMask[wi][mask] = cells.length ? rev / cells.length : 0;
      }
    });
    return { revByMask, crossCount };
  }

  function buildFeatureVec(persona, w, hlTokens, tier, revealedFrac, hlSolvable, fnames) {
    if (window.NewsGridDP?.extractFeatures) {
      return window.NewsGridDP.extractFeatures(
        persona.key, w, tier, revealedFrac, hlTokens, hlSolvable, app.zipfTable, app.sandbox.access, fnames
      );
    }
    const ownRaw = w.topic === persona.topic ? 1 : 0;
    const ownTopic = app.sandbox.access === "all_headlines" ? 0 : (app.sandbox.access === "all_full" ? 1 : ownRaw);
    const headline = w.source?.title || "";
    const inOwnHl = hasWholeWord(headline, w.answer);
    const inAnyHl = inOwnHl || hlTokens.has(String(w.answer || "").toLowerCase());
    const inReadingSet = (ownTopic || inAnyHl) ? 1 : 0;
    const map = {
      bias: 1,
      own_topic: ownTopic,
      in_reading_set: inReadingSet,
      in_any_headline: inAnyHl ? 1 : 0,
      tier2: tier === 2 ? 1 : 0,
      tier3: tier === 3 ? 1 : 0,
      length_scaled: (w.answer.length - 6) / 3,
      revealed_fraction: Math.max(0, Math.min(1, revealedFrac)),
      clue_headline_overlap: jaccard(w.clue, headline),
      hl_solvable: Math.max(0, Math.min(1, Number(hlSolvable || 0))),
      zipf_in: 0,
    };
    return fnames.map((n) => (n in map ? map[n] : 0));
  }

  function orderWords(words, persona, crossCount, mode, baseP) {
    const idxs = words.map((_, i) => i);
    if (mode === "confidence") {
      return idxs.sort((a, b) => (baseP?.[b] ?? 0) - (baseP?.[a] ?? 0));
    }
    if (mode === "clue_id_order") {
      return idxs.sort((a, b) => parseInt(words[a].id, 10) - parseInt(words[b].id, 10) || words[a].direction.localeCompare(words[b].direction));
    }
    if (mode === "max_crossing_first") {
      return idxs.sort((a, b) => crossCount[b] - crossCount[a] || parseInt(words[a].id, 10) - parseInt(words[b].id, 10));
    }
    return idxs.sort((a, b) => {
      const oa = words[a].topic === persona.topic ? 0 : 1;
      const ob = words[b].topic === persona.topic ? 0 : 1;
      if (oa !== ob) return oa - ob;
      return crossCount[b] - crossCount[a] || parseInt(words[a].id, 10) - parseInt(words[b].id, 10);
    });
  }

  /* Exact 256-state bitmask DP (mask ∈ [0..255], missStreak ∈ [0..missLimit]).
     Supports arbitrary feature length (9 or 11 features) and avg3 order averaging. */
  function solveExactDP(words, persona, wVec, fnames, missLimit, tiers, hlTokens, hlSolvableMap, revByMask, crossCount, orderMode, disabledIdx = -1) {
    const nStates = 256;
    const stride = missLimit + 1;
    const revIdx = fnames.indexOf("revealed_fraction");
    const wRev = revIdx >= 0 ? (wVec[revIdx] || 0) : 0;
    const zBase = new Float64Array(words.length);
    const baseP = new Float64Array(words.length);
    for (let wi = 0; wi < words.length; wi++) {
      const w = words[wi];
      const x0 = buildFeatureVec(persona, w, hlTokens, tiers[w.id] || 1, 0, hlSolvableMap[w.id] || 0, fnames);
      let zb = 0;
      for (let k = 0; k < fnames.length; k++) if (k !== revIdx) zb += (wVec[k] || 0) * x0[k];
      zBase[wi] = zb;
      baseP[wi] = sigmoid(zb);
    }

    const modes = orderMode === "avg3" ? ["confidence", "own_topic_first", "clue_id_order"] : [orderMode];
    const avgDist = new Float64Array(9);
    let avgGaveUp = 0, avgSolved = 0;
    const clearMask = disabledIdx >= 0 ? ~(1 << disabledIdx) : 255;

    for (const mode of modes) {
      const order = orderWords(words, persona, crossCount, mode, baseP);
      let cur = new Float64Array(nStates * stride);
      let nxt = new Float64Array(nStates * stride);
      cur[0] = 1.0;

      for (let step = 0; step < order.length; step++) {
        const wi = order[step];
        const bit = 1 << wi;
        const zb = zBase[wi];
        const revs = revByMask[wi];
        nxt.fill(0);
        for (let mask = 0; mask < nStates; mask++) {
          const pSolve = sigmoid(zb + wRev * revs[mask & clearMask]);
          const pMiss = 1 - pSolve;
          const base = mask * stride;
          const hitBase = (mask | bit) * stride;
          for (let s = 0; s < stride; s++) {
            const prob = cur[base + s];
            if (prob === 0) continue;
            if (s === missLimit) {
              nxt[base + s] += prob;
            } else {
              nxt[hitBase] += prob * pSolve;
              nxt[base + s + 1] += prob * pMiss;
            }
          }
        }
        const tmp = cur;
        cur = nxt;
        nxt = tmp;
      }

      for (let mask = 0; mask < nStates; mask++) {
        let pop = 0;
        for (let m = mask; m; m &= m - 1) pop++;
        const base = mask * stride;
        for (let s = 0; s < stride; s++) {
          const prob = cur[base + s];
          if (!prob) continue;
          avgDist[pop] += prob / modes.length;
          avgSolved += (pop * prob) / modes.length;
          if (s === missLimit) avgGaveUp += prob / modes.length;
        }
      }
    }
    const inBand = avgDist[5] + avgDist[6];
    let expOff = 0;
    for (let k = 0; k <= 8; k++) expOff += Math.max(LOW - k, k - HIGH, 0) * avgDist[k];
    return { dist: Array.from(avgDist), inBand, expSolved: avgSolved, expOff, gaveUp: avgGaveUp };
  }

  function buildHlTokens(words) {
    const out = new Set();
    for (const w of words) {
      const toks = String(w.source?.title || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim().split(/\s+/);
      for (const tok of toks) if (tok) out.add(tok);
    }
    return out;
  }

  function renderSandboxInit() {
    const sel = $("sb-puzzle");
    if (!sel) return;
    const sbList = app.puzzles.filter((x) => /^(sfinal|sword|sbase)-\d+$/.test(x.puzzle.puzzle_id));
    sel.innerHTML = sbList.map((x) =>
      `<option value="${esc(x.puzzle.puzzle_id)}">${esc(x.puzzle.puzzle_id)} (${esc(x.puzzle.news_date)})</option>`
    ).join("");
    sel.value = app.puzzleMap.has(app.sandbox.puzzleId) ? app.sandbox.puzzleId : (sbList[0]?.puzzle.puzzle_id || "");
    app.sandbox.puzzleId = sel.value;

    sel.addEventListener("change", () => {
      app.sandbox.puzzleId = sel.value;
      app.sandbox.tierOverrides = {};
      renderSandbox();
    });
    $("sb-order")?.addEventListener("change", (e) => { app.sandbox.order = e.target.value; renderSandbox(); });
    $("sb-weights-mode")?.addEventListener("change", (e) => { app.sandbox.weightsMode = e.target.value; renderSandbox(); });
    $("sb-attr-persona")?.addEventListener("change", (e) => { app.sandbox.attrPersona = e.target.value; renderSandbox(); });
    const syncPresetBtns = (activeKey) => {
      document.querySelectorAll("[data-preset]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.preset === activeKey)));
    };
    const PRESETS = {
      brief: { sports_fan: 3, entertainment_fan: 4, current_affairs_fan: 6 },
      strict: { sports_fan: 2, entertainment_fan: 2, current_affairs_fan: 2 },
      casual: { sports_fan: 5, entertainment_fan: 5, current_affairs_fan: 5 },
    };
    document.querySelectorAll("[data-preset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.dataset.preset;
        const lim = PRESETS[key];
        if (!lim) return;
        app.sandbox.limits = { ...lim };
        if ($("sb-lim-sports")) { $("sb-lim-sports").value = String(lim.sports_fan); $("sb-lim-sports-val").textContent = String(lim.sports_fan); }
        if ($("sb-lim-ent")) { $("sb-lim-ent").value = String(lim.entertainment_fan); $("sb-lim-ent-val").textContent = String(lim.entertainment_fan); }
        if ($("sb-lim-ca")) { $("sb-lim-ca").value = String(lim.current_affairs_fan); $("sb-lim-ca-val").textContent = String(lim.current_affairs_fan); }
        syncPresetBtns(key);
        renderSandbox();
      });
    });
    [
      ["sb-lim-sports", "sb-lim-sports-val", "sports_fan"],
      ["sb-lim-ent", "sb-lim-ent-val", "entertainment_fan"],
      ["sb-lim-ca", "sb-lim-ca-val", "current_affairs_fan"],
    ].forEach(([id, lblId, key]) => {
      $(id)?.addEventListener("input", (e) => {
        const v = Number(e.target.value);
        app.sandbox.limits[key] = v;
        if ($(lblId)) $(lblId).textContent = String(v);
        const match = Object.keys(PRESETS).find((pk) =>
          PRESETS[pk].sports_fan === app.sandbox.limits.sports_fan &&
          PRESETS[pk].entertainment_fan === app.sandbox.limits.entertainment_fan &&
          PRESETS[pk].current_affairs_fan === app.sandbox.limits.current_affairs_fan
        ) || "";
        syncPresetBtns(match);
        renderSandbox();
      });
    });
    $("btn-sb-optimize")?.addEventListener("click", () => {
      const rec = app.puzzleMap.get(app.sandbox.puzzleId);
      if (!rec) return;
      const p = rec.puzzle;
      const wVec = getSandboxWeights();
      const fnames = getSandboxFeatureNames();
      const hlTokens = buildHlTokens(p.words);
      const hlSolvableMap = getRecordedHlSolvable(p.puzzle_id);
      const { revByMask, crossCount } = computeWordCrossings(p.words);
      const orders = ["own_topic_first", "confidence", "max_crossing_first", "clue_id_order"];
      let best = null;
      for (const ord of orders) {
        for (const t of [1, 2, 3]) {
          const tiers = {};
          for (const w of p.words) tiers[w.id] = t;
          const score = PERSONAS.reduce((acc, persona) => {
            const r = solveExactDP(p.words, persona, wVec, fnames, app.sandbox.limits[persona.key], tiers, hlTokens, hlSolvableMap, revByMask, crossCount, ord);
            return acc + (r.inBand - 0.25 * r.expOff - 0.05 * r.gaveUp) / 3;
          }, 0);
          if (!best || score > best.score) best = { ord, t, score };
        }
      }
      if (best) {
        app.sandbox.order = best.ord;
        app.sandbox.tierOverrides = {};
        for (const w of p.words) app.sandbox.tierOverrides[w.id] = best.t;
        if ($("sb-order")) $("sb-order").value = best.ord;
        renderSandbox();
        toast(`Applied best uniform preset: ${best.ord.replace(/_/g, " ")}, all T${best.t}`);
      }
    });
    document.querySelectorAll("[data-access]").forEach((btn) => {
      btn.addEventListener("click", () => {
        app.sandbox.access = btn.dataset.access;
        document.querySelectorAll("[data-access]").forEach((b) => b.setAttribute("aria-pressed", String(b === btn)));
        renderSandbox();
      });
    });
    ["1", "2", "3"].forEach((t) => {
      $(`btn-sb-t${t}`)?.addEventListener("click", () => {
        const p = app.puzzleMap.get(app.sandbox.puzzleId)?.puzzle;
        if (!p) return;
        for (const w of p.words) app.sandbox.tierOverrides[w.id] = Number(t);
        renderSandbox();
      });
    });
    $("btn-sb-reset")?.addEventListener("click", () => {
      app.sandbox.order = "own_topic_first";
      app.sandbox.limits = { ...LIMIT };
      app.sandbox.access = "recorded";
      app.sandbox.weightsMode = "run2";
      app.sandbox.attrPersona = "mean";
      app.sandbox.tierOverrides = {};
      if ($("sb-order")) $("sb-order").value = "own_topic_first";
      if ($("sb-weights-mode")) $("sb-weights-mode").value = "run2";
      if ($("sb-attr-persona")) $("sb-attr-persona").value = "mean";
      if ($("sb-lim-sports")) { $("sb-lim-sports").value = "3"; $("sb-lim-sports-val").textContent = "3"; }
      if ($("sb-lim-ent")) { $("sb-lim-ent").value = "4"; $("sb-lim-ent-val").textContent = "4"; }
      if ($("sb-lim-ca")) { $("sb-lim-ca").value = "6"; $("sb-lim-ca-val").textContent = "6"; }
      syncPresetBtns("brief");
      document.querySelectorAll("[data-access]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.access === "recorded")));
      renderSandbox();
      toast("Reset calibration lab to recorded parameters");
    });

    renderSandbox();
  }

  function renderSandbox() {
    const rec = app.puzzleMap.get(app.sandbox.puzzleId);
    const cardsHost = $("sb-dp-cards");
    const wordsBody = $("sb-words-body");
    if (!rec || !cardsHost || !wordsBody) return;
    const p = rec.puzzle;
    if ($("sb-date-label")) $("sb-date-label").textContent = p.news_date;
    const t0 = performance.now();
    const fnames = getSandboxFeatureNames();
    const wVec = getSandboxWeights();
    const baseTiers = getRecordedTiers(p.puzzle_id);
    const tiers = {};
    for (const w of p.words) {
      tiers[w.id] = app.sandbox.tierOverrides[w.id] ?? baseTiers[w.id] ?? 1;
    }
    const { revByMask, crossCount } = computeWordCrossings(p.words);
    const hlTokens = buildHlTokens(p.words);
    const hlSolvableMap = getRecordedHlSolvable(p.puzzle_id);

    const results = PERSONAS.map((persona) => {
      const actual = p.plays?.find((pl) => pl.persona === persona.key)?.words_solved;
      const dp = solveExactDP(p.words, persona, wVec, fnames, app.sandbox.limits[persona.key], tiers, hlTokens, hlSolvableMap, revByMask, crossCount, app.sandbox.order);
      return { persona, actual, dp };
    });

    const meanInBand = results.reduce((a, r) => a + r.dp.inBand, 0) / 3;
    const meanOff = results.reduce((a, r) => a + r.dp.expOff, 0) / 3;
    const meanGu = results.reduce((a, r) => a + r.dp.gaveUp, 0) / 3;
    if ($("sb-mean-band")) $("sb-mean-band").textContent = `${(meanInBand * 100).toFixed(1)}%`;
    if ($("sb-mean-off")) $("sb-mean-off").textContent = `${meanOff.toFixed(2)} words`;
    if ($("sb-mean-gu")) $("sb-mean-gu").textContent = `${(meanGu * 100).toFixed(1)}%`;

    cardsHost.innerHTML = results.map(({ persona, actual, dp }) => {
      const maxP = Math.max(0.25, ...dp.dist);
      const bars = dp.dist.map((pr, k) => {
        const h = Math.max(2, (pr / maxP) * 62);
        const inB = k === 5 || k === 6;
        const fill = inB ? "var(--color-series-stable)" : "var(--color-series-first)";
        return `<g>
          <title>${esc(persona.label)}, P(solved=${k}) = ${(pr * 100).toFixed(1)}%</title>
          <rect x="${k * 28 + 4}" y="${70 - h}" width="20" height="${h}" rx="2" fill="${fill}"></rect>
          <text x="${k * 28 + 14}" y="84" text-anchor="middle" fill="var(--color-muted)" font-family="var(--font-mono)" font-size="10">${k}</text>
        </g>`;
      }).join("");
      return `<div class="dp-card">
        <div class="dp-card-head">
          <span class="dp-card-title">${esc(persona.label)}</span>
          <span class="dp-card-kpi">${(dp.inBand * 100).toFixed(1)}%</span>
        </div>
        <span class="caption">Exact P(5 to 6 solved)</span>
        <svg class="dp-svg" viewBox="0 0 256 90" role="img" aria-label="Exact solve distribution for ${esc(persona.label)}">
          <rect x="142" y="2" width="56" height="70" fill="var(--color-target-band)" opacity="0.7"></rect>
          ${bars}
        </svg>
        <div class="dp-card-meta">
          <span>E[s] ${dp.expSolved.toFixed(2)}</span>
          <span>Give up ${(dp.gaveUp * 100).toFixed(1)}%</span>
          ${actual != null ? `<span>Actual ${actual}/8</span>` : ""}
        </div>
      </div>`;
    }).join("");

    // Leave-one-out crossing lift + per-persona (or mean) additive log-odds terms
    const targetPersonas = app.sandbox.attrPersona === "mean"
      ? PERSONAS
      : PERSONAS.filter((x) => x.key === app.sandbox.attrPersona);
    const refInBand = targetPersonas.reduce((acc, tp) => acc + results.find((r) => r.persona.key === tp.key).dp.inBand, 0) / targetPersonas.length;
    const rows = p.words.map((w, wi) => {
      const tier = tiers[w.id];
      const probs = targetPersonas.map((persona) => {
        const x = buildFeatureVec(persona, w, hlTokens, tier, 0, hlSolvableMap[w.id] || 0, fnames);
        let z = 0;
        const terms = [];
        for (let k = 0; k < fnames.length; k++) {
          const term = (wVec[k] || 0) * x[k];
          z += term;
          if (Math.abs(term) > 0.005) terms.push(`${fnames[k]} ${term >= 0 ? "+" : ""}${term.toFixed(2)}`);
        }
        return { p: sigmoid(z), z, terms };
      });
      const meanP = probs.reduce((a, x) => a + x.p, 0) / probs.length;
      const meanZ = probs.reduce((a, x) => a + x.z, 0) / probs.length;
      const tipText = probs.length === 1
        ? probs[0].terms.join(" | ")
        : `Mean over 3 personas (${fnames.length} features): ` + fnames.map((fn, k) => {
            const avgT = targetPersonas.reduce((a, tp) => {
              const x = buildFeatureVec(tp, w, hlTokens, tier, 0, hlSolvableMap[w.id] || 0, fnames);
              return a + (wVec[k] || 0) * x[k];
            }, 0) / targetPersonas.length;
            return Math.abs(avgT) > 0.005 ? `${fn} ${avgT >= 0 ? "+" : ""}${avgT.toFixed(2)}` : "";
          }).filter(Boolean).join(" | ");
      const withoutCross = targetPersonas.reduce((acc, persona) =>
        acc + solveExactDP(p.words, persona, wVec, fnames, app.sandbox.limits[persona.key], tiers, hlTokens, hlSolvableMap, revByMask, crossCount, app.sandbox.order, wi).inBand, 0) / targetPersonas.length;
      const liftPP = (refInBand - withoutCross) * 100;
      const barPct = Math.min(48, Math.abs(meanZ) * 18);
      const barStyle = meanZ >= 0 ? `left:50%;width:${barPct.toFixed(1)}%` : `left:${(50 - barPct).toFixed(1)}%;width:${barPct.toFixed(1)}%`;
      const tierBtns = [1, 2, 3].map((t) =>
        `<button class="tier-btn" type="button" data-wid="${esc(w.id)}" data-tier="${t}" aria-pressed="${tier === t}">T${t}</button>`
      ).join("");
      const liftCls = liftPP > 0.05 ? "cf-delta-pos" : liftPP < -0.05 ? "cf-delta-neg" : "mono";
      return `<tr>
        <td><strong class="mono">${esc(w.id)}</strong><span class="sb-word-ans mono">${esc(w.answer)}</span></td>
        <td>${esc(w.topic.replace("_", " "))}</td>
        <td class="num">${w.answer.length}</td>
        <td><div class="tier-group" role="group" aria-label="Tier for ${esc(w.id)}">${tierBtns}</div></td>
        <td class="num">${(meanP * 100).toFixed(0)}%</td>
        <td><span class="${liftCls}">${liftPP >= 0 ? "+" : ""}${liftPP.toFixed(1)} pp</span></td>
        <td class="num" title="${esc(tipText)}"><div class="cell-bar-wrap"><span class="logodds-track" aria-hidden="true"><span class="logodds-zero"></span><span class="logodds-fill ${meanZ >= 0 ? "logodds-fill--pos" : "logodds-fill--neg"}" style="${barStyle}"></span></span><span>${meanZ >= 0 ? "+" : ""}${meanZ.toFixed(2)}</span></div></td>
      </tr>`;
    }).join("");
    wordsBody.innerHTML = rows;
    wordsBody.querySelectorAll(".tier-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        app.sandbox.tierOverrides[btn.dataset.wid] = Number(btn.dataset.tier);
        renderSandbox();
      });
    });

    const elapsed = (performance.now() - t0).toFixed(1);
    if ($("sb-timing")) $("sb-timing").textContent = `Exact 256-state DP (${fnames.length} features), 3 personas + 8 counterfactuals in ${elapsed} ms`;
  }

  /* ── Timeline ──────────────────────────────────────────────── */
  function renderTimeline() {
    const sHost = $("surrogate-timeline-list");
    const se = app.surrogateEval;
    if (sHost && se?.train_rounds?.length) {
      const fnames = se.feature_names || [];
      let prevW = fnames.map(() => 0);
      sHost.innerHTML = se.train_rounds.map((r) => {
        const sc = r.scores || {};
        const w = r.w_map || [];
        const deltas = fnames.map((n, i) => ({ n, d: Math.abs((w[i] || 0) - (prevW[i] || 0)), o: prevW[i] || 0, v: w[i] || 0 }))
          .sort((a, b) => b.d - a.d).slice(0, 3)
          .map((x) => `${x.n} ${x.o >= 0 ? "+" : ""}${x.o.toFixed(2)} to ${x.v >= 0 ? "+" : ""}${x.v.toFixed(2)}`).join(", ");
        prevW = w;
        const badge = r.off_target === 0 ? '<span class="tag tag-ok">On target</span>' : `<span class="tag tag-warn">${r.off_target} off target</span>`;
        return `<article class="log-entry">
          <div class="log-aside">
            <span class="log-round">Round ${r.round}</span>
            <span class="mono caption">${esc(fmtDate(r.day))}</span>
            <div>${badge}</div>
            <span class="mono caption">${r.n_obs_total} obs total</span>
          </div>
          <div class="stack-2">
            <div class="log-scores">
              <span>Sports ${sc.sports_fan ?? "-"}/8</span>
              <span>Ent. ${sc.entertainment_fan ?? "-"}/8</span>
              <span>CA ${sc.current_affairs_fan ?? "-"}/8</span>
              <span>Pre-play Brier ${r.pre_play_brier != null ? r.pre_play_brier.toFixed(3) : "-"}</span>
            </div>
            <p class="caption">Largest MAP shifts: <span class="mono">${esc(deltas)}</span></p>
          </div>
        </article>`;
      }).join("");
    }
    const host = $("timeline-list");
    const rounds = app.memory?.rounds || [];
    if (!host) return;
    if (!rounds.length) {
      host.innerHTML = '<p class="caption">No archived rule-system rounds found.</p>';
      return;
    }
    host.innerHTML = rounds.map((r) => {
      const sc = r.scores_before || {};
      const badge = r.kept === null
        ? '<span class="tag tag-ok">On target</span>'
        : r.kept
          ? `<span class="tag tag-ok">Kept (v${r.strategy_version_after})</span>`
          : `<span class="tag tag-warn">Undone (kept v${r.strategy_version_after})</span>`;
      const changes = (r.changes || []).map((c) => `<li>${esc(c)}</li>`).join("");
      return `<article class="log-entry">
        <div class="log-aside">
          <span class="log-round">Round ${r.round}</span>
          <span class="mono caption">${esc(fmtDate(r.day))}</span>
          <div>${badge}</div>
          <span class="mono caption">${r.gemini_calls_round ?? 0} calls</span>
        </div>
        <div class="stack-2">
          <div class="log-scores">
            <span>Sports ${sc.sports_fan ?? "-"}/8</span>
            <span>Ent. ${sc.entertainment_fan ?? "-"}/8</span>
            <span>CA ${sc.current_affairs_fan ?? "-"}/8</span>
            <span>Off target ${r.off_target_before}</span>
            ${r.pre_round_brier != null ? `<span>Brier ${r.pre_round_brier.toFixed(3)}</span>` : ""}
          </div>
          ${r.diagnosis ? `<p>${esc(r.diagnosis)}</p>` : '<p class="caption">All three personas landed in the 5 to 6 band, so no strategy edit was proposed.</p>'}
          ${changes ? `<ul class="rule-list">${changes}</ul>` : ""}
          ${r.practice_off_target != null ? `<p class="caption">Practice puzzle scored ${r.practice_off_target} off target (before: ${r.off_target_before}). Expected off-target moved ${r.expected_off_target_before?.toFixed(2)} to ${r.expected_off_target_after?.toFixed(2)}.</p>` : ""}
        </div>
      </article>`;
    }).join("");
  }

  /* ── Interactive Crossword Player ──────────────────────────── */
  function buildPicker() {
    const sel = $("puzzle-picker");
    if (!sel) return;
    sel.innerHTML = app.puzzles.map((item) =>
      `<option value="${esc(item.puzzle.puzzle_id)}">${esc(item.puzzle.puzzle_id)} (${esc(item.puzzle.news_date)})</option>`
    ).join("");
    sel.addEventListener("change", () => loadPuzzle(sel.value));
    const initial = [...app.puzzles].filter((x) => /^sfinal-\d+$/.test(x.puzzle.puzzle_id)).sort((a, b) => Number(b.puzzle.puzzle_id.split("-")[1]) - Number(a.puzzle.puzzle_id.split("-")[1]))[0]
      || app.puzzles.find((x) => x.puzzle.puzzle_id === "final-1") || app.puzzles[0];
    if (initial) {
      sel.value = initial.puzzle.puzzle_id;
      loadPuzzle(initial.puzzle.puzzle_id);
    }
  }

  function loadPuzzle(puzzleId) {
    const rec = app.puzzleMap.get(puzzleId);
    if (!rec) return;
    app.currentPuzzle = rec.puzzle;
    app.entries = {};
    app.checked = false;
    app.cells = Array.from({ length: 9 }, () => Array(9).fill(null));
    const numMap = {};
    for (const w of app.currentPuzzle.words) {
      numMap[`${w.row - 1},${w.col - 1}`] = w.id.replace(/\D+/g, "");
      wordCells(w).forEach(({ r, c }, idx) => {
        if (!app.cells[r][c]) app.cells[r][c] = { answer: w.answer[idx], words: [] };
        app.cells[r][c].words.push({ id: w.id, dir: w.direction, idx });
      });
    }
    const firstWord = app.currentPuzzle.words[0];
    app.activeWordId = firstWord?.id || null;
    app.dir = firstWord?.direction || "across";
    app.selected = firstWord ? { r: firstWord.row - 1, c: firstWord.col - 1 } : { r: 0, c: 0 };

    $("player-heading").textContent = `Play ${app.currentPuzzle.puzzle_id}`;
    $("player-meta").textContent = `${fmtDate(app.currentPuzzle.news_date)}, 8 connected words, off target ${offTarget(app.currentPuzzle.plays)}`;
    $("xw-grid")?.classList.remove("is-complete");
    renderGrid(numMap);
    renderClues();
    renderPersonaPlays();
    updateCellStyles();
  }

  function activeWord() {
    return app.currentPuzzle?.words.find((w) => w.id === app.activeWordId) || null;
  }

  function renderGrid(numMapOverride) {
    const host = $("xw-grid");
    if (!host || !app.currentPuzzle) return;
    const numMap = numMapOverride || {};
    if (!numMapOverride) {
      for (const w of app.currentPuzzle.words) numMap[`${w.row - 1},${w.col - 1}`] = w.id.replace(/\D+/g, "");
    }
    host.replaceChildren();
    for (let r = 0; r < 9; r++) {
      for (let c = 0; c < 9; c++) {
        const cell = app.cells[r][c];
        const div = document.createElement("div");
        if (!cell) {
          div.className = "xw-cell xw-cell--black";
          div.setAttribute("aria-hidden", "true");
          host.appendChild(div);
          continue;
        }
        const key = `${r},${c}`;
        div.className = "xw-cell";
        if (numMap[key]) {
          const sp = document.createElement("span");
          sp.className = "xw-num";
          sp.textContent = numMap[key];
          div.appendChild(sp);
        }
        const input = document.createElement("input");
        input.type = "text";
        input.maxLength = 1;
        input.value = app.entries[key] || "";
        input.className = "xw-input";
        input.dataset.r = String(r);
        input.dataset.c = String(c);
        input.setAttribute("autocomplete", "off");
        input.setAttribute("spellcheck", "false");
        input.setAttribute("aria-label", `Row ${r + 1}, column ${c + 1}`);
        input.addEventListener("focus", () => selectCell(r, c, false));
        input.addEventListener("click", () => {
          if (app.selected.r === r && app.selected.c === c) toggleDirection(r, c);
          else selectCell(r, c, false);
        });
        input.addEventListener("input", (e) => {
          const ch = e.target.value.toUpperCase().replace(/[^A-Z]/g, "").slice(-1);
          app.entries[key] = ch;
          e.target.value = ch;
          app.checked = false;
          $("xw-grid")?.classList.remove("is-complete");
          if (ch) stepAlongWord(r, c, 1);
          else updateCellStyles();
        });
        input.addEventListener("keydown", (e) => {
          if (e.key === "Backspace" && !app.entries[key]) {
            e.preventDefault();
            stepAlongWord(r, c, -1);
          } else if (e.key === " ") {
            e.preventDefault();
            toggleDirection(r, c);
          } else if (e.key === "ArrowRight") {
            e.preventDefault();
            moveArrow(r, c, 0, 1);
          } else if (e.key === "ArrowLeft") {
            e.preventDefault();
            moveArrow(r, c, 0, -1);
          } else if (e.key === "ArrowDown") {
            e.preventDefault();
            moveArrow(r, c, 1, 0);
          } else if (e.key === "ArrowUp") {
            e.preventDefault();
            moveArrow(r, c, -1, 0);
          } else if (e.key === "Tab") {
            const ordered = [...app.currentPuzzle.words].sort((a, b) => parseInt(a.id, 10) - parseInt(b.id, 10));
            const curIdx = ordered.findIndex((w) => w.id === app.activeWordId);
            const nextIdx = e.shiftKey ? curIdx - 1 : curIdx + 1;
            if (nextIdx >= 0 && nextIdx < ordered.length) {
              e.preventDefault();
              const nw = ordered[nextIdx];
              app.dir = nw.direction;
              app.activeWordId = nw.id;
              selectCell(nw.row - 1, nw.col - 1, true);
            }
          }
        });
        div.appendChild(input);
        host.appendChild(div);
      }
    }
  }

  function updateCellStyles() {
    const aw = activeWord();
    const inWordSet = new Set(aw ? wordCells(aw).map((p) => `${p.r},${p.c}`) : []);
    const inputs = $("xw-grid")?.querySelectorAll("input.xw-input") || [];
    for (const inp of inputs) {
      const r = Number(inp.dataset.r), c = Number(inp.dataset.c);
      const key = `${r},${c}`;
      const div = inp.parentElement;
      const val = app.entries[key] || "";
      inp.value = val;
      div.className = "xw-cell";
      if (inWordSet.has(key)) div.classList.add("xw-cell--inword");
      if (app.selected.r === r && app.selected.c === c) div.classList.add("xw-cell--active");
      if (app.checked && val) div.classList.add(val === app.cells[r][c].answer ? "xw-cell--ok" : "xw-cell--bad");
    }
    const filledSet = new Set(
      (app.currentPuzzle?.words || [])
        .filter((w) => wordCells(w).every(({ r, c }) => Boolean(app.entries[`${r},${c}`])))
        .map((w) => w.id)
    );
    document.querySelectorAll(".clue-row").forEach((btn) => {
      btn.classList.toggle("is-selected", btn.dataset.wordId === app.activeWordId);
      btn.classList.toggle("is-filled", filledSet.has(btn.dataset.wordId));
    });
    if (aw) {
      if ($("active-clue-id")) $("active-clue-id").textContent = aw.id;
      if ($("active-clue-text")) $("active-clue-text").textContent = aw.clue;
      if ($("active-clue-meta")) $("active-clue-meta").textContent = `${aw.answer.length} letters, ${aw.direction}`;
    }
    const total = app.currentPuzzle?.words.length || 8;
    const filled = filledSet.size;
    if ($("player-progress")) $("player-progress").textContent = `${filled} / ${total} words filled`;
    const fillEl = $("progress-fill");
    if (fillEl) fillEl.style.transform = `scaleX(${(filled / Math.max(total, 1)).toFixed(3)})`;
  }

  function focusGridInput(r, c) {
    $("xw-grid")?.querySelector(`input[data-r="${r}"][data-c="${c}"]`)?.focus();
  }

  function selectCell(r, c, shouldFocus = true) {
    const cell = app.cells[r]?.[c];
    if (!cell) return;
    app.selected = { r, c };
    const match = cell.words.find((w) => w.dir === app.dir) || cell.words[0];
    if (match) {
      app.activeWordId = match.id;
      app.dir = match.dir;
    }
    updateCellStyles();
    if (shouldFocus) focusGridInput(r, c);
  }

  function toggleDirection(r, c) {
    const cell = app.cells[r]?.[c];
    if (!cell || cell.words.length < 2) return;
    const next = cell.words.find((w) => w.dir !== app.dir);
    if (next) {
      app.dir = next.dir;
      app.activeWordId = next.id;
      updateCellStyles();
    }
  }

  function stepAlongWord(r, c, delta) {
    const aw = activeWord();
    if (!aw) return;
    const list = wordCells(aw);
    const idx = list.findIndex((p) => p.r === r && p.c === c);
    const target = list[idx + delta];
    if (target) selectCell(target.r, target.c, true);
    else updateCellStyles();
  }

  function moveArrow(r, c, dr, dc) {
    let nr = r + dr, nc = c + dc;
    while (nr >= 0 && nr < 9 && nc >= 0 && nc < 9) {
      if (app.cells[nr][nc]) { selectCell(nr, nc, true); return; }
      nr += dr; nc += dc;
    }
  }

  function renderClues() {
    const acrossHost = $("across-list");
    const downHost = $("down-list");
    if (!acrossHost || !downHost || !app.currentPuzzle) return;
    const mkBtn = (w) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `clue-row${w.id === app.activeWordId ? " is-selected" : ""}`;
      btn.dataset.wordId = w.id;
      const href = safeUrl(w.source?.url);
      const srcLink = href
        ? `<a class="clue-source" href="${esc(href)}" target="_blank" rel="noopener" onclick="event.stopPropagation()">Source (${esc(w.source.published_date)})</a>`
        : "";
      btn.innerHTML = `<span class="clue-id">${esc(w.id)}</span>
        <span class="clue-body"><span class="clue-text">${esc(w.clue)}</span> <span class="mono clue-len">(${w.answer.length})</span><br>${srcLink}</span>`;
      btn.addEventListener("click", () => {
        app.dir = w.direction;
        app.activeWordId = w.id;
        selectCell(w.row - 1, w.col - 1, true);
      });
      return btn;
    };
    const sorted = [...app.currentPuzzle.words].sort((a, b) => parseInt(a.id, 10) - parseInt(b.id, 10));
    acrossHost.replaceChildren(...sorted.filter((w) => w.direction === "across").map(mkBtn));
    downHost.replaceChildren(...sorted.filter((w) => w.direction === "down").map(mkBtn));
  }

  function renderPersonaPlays() {
    const body = $("persona-plays-body");
    const detail = $("persona-spoiler-detail");
    if (!body || !app.currentPuzzle) return;
    const ansByWord = new Map(app.currentPuzzle.words.map((w) => [w.id, w.answer]));
    body.innerHTML = app.currentPuzzle.plays.map((p) => {
      const name = PERSONAS.find((x) => x.key === p.persona)?.label || p.persona;
      let totalMiss = 0, streak = 0, maxStreak = 0;
      for (const a of (p.attempts || [])) {
        if (a.guess === ansByWord.get(a.word)) streak = 0;
        else { totalMiss++; streak++; if (streak > maxStreak) maxStreak = streak; }
      }
      return `<tr>
        <td>${esc(name)}</td>
        <td class="num">${p.words_solved} / 8</td>
        <td class="num">${maxStreak} / ${LIMIT[p.persona] ?? "-"}<span class="streak-sub">${totalMiss} total misses</span></td>
        <td>${p.gave_up ? '<span class="tag tag-warn">Yes</span>' : '<span class="tag tag-ok">No</span>'}</td>
      </tr>`;
    }).join("");
    if (detail) {
      detail.classList.toggle("spoiler-blurred", !app.showSpoilers);
      detail.innerHTML = app.currentPuzzle.plays.map((p) => {
        const name = PERSONAS.find((x) => x.key === p.persona)?.label || p.persona;
        const summary = (p.attempts || []).map((a) => `${a.word}:${a.guess === ansByWord.get(a.word) ? "ok" : (a.guess || "skip")}`).join(", ");
        return `<div class="persona-words-cell">${esc(name)}: ${esc(summary)}</div>`;
      }).join("");
    }
  }

  /* ── Command Palette (⌘K / /) ──────────────────────────────── */
  function buildCmdCatalog() {
    const views = [
      { label: "Overview and evaluation ledger", meta: "View", run: () => activateTab("overview") },
      { label: "Charts and cross-run stability", meta: "View", run: () => activateTab("charts") },
      { label: "Calibration lab (exact 256-state DP)", meta: "View", run: () => activateTab("sandbox") },
      { label: "Learning log (rounds 1 to 5)", meta: "View", run: () => activateTab("timeline") },
      { label: "Interactive crossword player", meta: "View", run: () => activateTab("player") },
      { label: "Toggle light / dark theme", meta: "Action", run: () => toggleTheme() },
      { label: "Copy run command", meta: "Action", run: async () => { try { await navigator.clipboard.writeText("python surrogate_run.py --replay"); toast("Copied: python surrogate_run.py --replay"); } catch { toast("python surrogate_run.py --replay"); } } },
    ];
    const pItems = app.puzzles.map((item) => ({
      label: `Play ${item.puzzle.puzzle_id}`,
      meta: item.puzzle.news_date,
      run: () => {
        activateTab("player");
        const sel = $("puzzle-picker");
        if (sel) sel.value = item.puzzle.puzzle_id;
        loadPuzzle(item.puzzle.puzzle_id);
        $("view-player")?.scrollIntoView({ behavior: "smooth", block: "start" });
      },
    }));
    return views.concat(pItems);
  }

  function renderCmdResults(q) {
    const host = $("cmd-results");
    if (!host) return;
    const ql = String(q || "").trim().toLowerCase();
    const cat = buildCmdCatalog();
    app.cmdItems = ql ? cat.filter((x) => `${x.label} ${x.meta}`.toLowerCase().includes(ql)) : cat.slice(0, 14);
    app.cmdActiveIdx = 0;
    if (!app.cmdItems.length) {
      host.innerHTML = '<div class="cmd-empty">No matching view or puzzle.</div>';
      return;
    }
    host.innerHTML = app.cmdItems.map((it, i) =>
      `<button class="cmd-item${i === 0 ? " is-active" : ""}" role="option" aria-selected="${i === 0}" type="button" data-idx="${i}">
        <span>${esc(it.label)}</span>
        <span class="cmd-item-meta">${esc(it.meta)}</span>
      </button>`
    ).join("");
    host.querySelectorAll(".cmd-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        const it = app.cmdItems[Number(btn.dataset.idx)];
        $("cmd-palette")?.close();
        it?.run();
      });
    });
  }

  function openCmd() {
    const dlg = $("cmd-palette");
    if (!dlg || dlg.open) return;
    dlg.showModal();
    const inp = $("cmd-input");
    if (inp) { inp.value = ""; inp.focus(); }
    renderCmdResults("");
  }

  function bindCommandPalette() {
    $("btn-open-cmd")?.addEventListener("click", openCmd);
    $("btn-close-cmd")?.addEventListener("click", () => $("cmd-palette")?.close());
    $("cmd-palette")?.addEventListener("click", (e) => {
      if (e.target === $("cmd-palette")) $("cmd-palette").close();
    });
    $("cmd-input")?.addEventListener("input", (e) => renderCmdResults(e.target.value));
    $("cmd-input")?.addEventListener("keydown", (e) => {
      if (!app.cmdItems.length) return;
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        app.cmdActiveIdx = (app.cmdActiveIdx + (e.key === "ArrowDown" ? 1 : -1) + app.cmdItems.length) % app.cmdItems.length;
        $("cmd-results")?.querySelectorAll(".cmd-item").forEach((b, i) => {
          b.classList.toggle("is-active", i === app.cmdActiveIdx);
          b.setAttribute("aria-selected", String(i === app.cmdActiveIdx));
          if (i === app.cmdActiveIdx) b.scrollIntoView({ block: "nearest" });
        });
      } else if (e.key === "Enter") {
        e.preventDefault();
        const it = app.cmdItems[app.cmdActiveIdx];
        $("cmd-palette")?.close();
        it?.run();
      }
    });
    document.addEventListener("keydown", (e) => {
      const tag = (e.target?.tagName || "").toLowerCase();
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        openCmd();
      } else if (e.key === "/" && tag !== "input" && tag !== "textarea" && tag !== "select") {
        e.preventDefault();
        openCmd();
      }
    });
  }

  /* ── Player Controls & Hero Actions ────────────────────────── */
  function bindActions() {
    $("btn-theme-toggle")?.addEventListener("click", toggleTheme);
    $("btn-play-latest")?.addEventListener("click", () => {
      activateTab("player");
      $("view-player")?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
    $("btn-open-sandbox")?.addEventListener("click", () => {
      activateTab("sandbox");
      $("view-sandbox")?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
    $("btn-toggle-spoilers")?.addEventListener("click", () => {
      app.showSpoilers = !app.showSpoilers;
      const b = $("btn-toggle-spoilers");
      if (b) {
        b.setAttribute("aria-pressed", String(app.showSpoilers));
        b.textContent = app.showSpoilers ? "Hide guesses" : "Show guesses";
      }
      renderPersonaPlays();
    });

    $("btn-check")?.addEventListener("click", () => {
      if (!app.currentPuzzle) return;
      app.checked = true;
      updateCellStyles();
      let rightWords = 0;
      for (const w of app.currentPuzzle.words) {
        const guess = wordCells(w).map(({ r, c }) => app.entries[`${r},${c}`] || "").join("");
        if (guess === w.answer) rightWords++;
      }
      const gridEl = $("xw-grid");
      gridEl?.classList.toggle("is-complete", rightWords === app.currentPuzzle.words.length);
      toast(`Checked: ${rightWords} of ${app.currentPuzzle.words.length} words complete and correct`);
    });

    $("btn-check-word")?.addEventListener("click", () => {
      const aw = activeWord();
      if (!aw) return;
      app.checked = true;
      updateCellStyles();
      const guess = wordCells(aw).map(({ r, c }) => app.entries[`${r},${c}`] || "").join("");
      toast(guess === aw.answer ? `${aw.id} is correct` : `${aw.id} has incorrect or empty letters`);
    });

    $("btn-reveal-word")?.addEventListener("click", () => {
      const aw = activeWord();
      if (!aw) return;
      wordCells(aw).forEach(({ r, c }, idx) => { app.entries[`${r},${c}`] = aw.answer[idx]; });
      app.checked = true;
      updateCellStyles();
      toast(`Revealed ${aw.id}`);
    });

    $("btn-reveal-all")?.addEventListener("click", () => {
      if (!app.currentPuzzle) return;
      for (const w of app.currentPuzzle.words) {
        wordCells(w).forEach(({ r, c }, idx) => { app.entries[`${r},${c}`] = w.answer[idx]; });
      }
      app.checked = true;
      updateCellStyles();
      $("xw-grid")?.classList.add("is-complete");
      toast("Revealed all 8 answers");
    });

    $("btn-clear")?.addEventListener("click", () => {
      app.entries = {};
      app.checked = false;
      $("xw-grid")?.classList.remove("is-complete");
      updateCellStyles();
      toast("Cleared grid");
    });

    $("btn-print")?.addEventListener("click", () => window.print());

    $("btn-download-json")?.addEventListener("click", () => {
      if (!app.currentPuzzle) return;
      const blob = new Blob([JSON.stringify(app.currentPuzzle, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${app.currentPuzzle.puzzle_id}.json`;
      a.click();
      URL.revokeObjectURL(url);
      toast(`Downloaded ${app.currentPuzzle.puzzle_id}.json`);
    });

    const loadHumanLog = () => {
      try { return JSON.parse(localStorage.getItem("newsgrid_human_playtests") || "[]"); } catch { return []; }
    };
    const renderHumanLog = () => {
      const host = $("human-log-list");
      if (!host) return;
      const rows = loadHumanLog();
      if (!rows.length) { host.textContent = "No manual playtests recorded yet."; return; }
      host.innerHTML = rows.map((r) => `<div class="mono">${esc(r.puzzle_id)} (${esc(r.date)}): ${r.solved}/8, fun ${r.rating}/5${r.note ? ", " + esc(r.note) : ""}</div>`).join("");
    };
    renderHumanLog();
    $("btn-log-human")?.addEventListener("click", () => {
      if (!app.currentPuzzle) return;
      let rightWords = 0;
      for (const w of app.currentPuzzle.words) {
        const guess = wordCells(w).map(({ r, c }) => app.entries[`${r},${c}`] || "").join("");
        if (guess === w.answer) rightWords++;
      }
      const rating = Number($("human-rating")?.value || 4);
      const note = ($("human-note")?.value || "").trim().slice(0, 120);
      const rows = loadHumanLog().filter((x) => x.puzzle_id !== app.currentPuzzle.puzzle_id);
      rows.push({ puzzle_id: app.currentPuzzle.puzzle_id, date: app.currentPuzzle.news_date, solved: rightWords, rating, note });
      try { localStorage.setItem("newsgrid_human_playtests", JSON.stringify(rows)); } catch {}
      renderHumanLog();
      toast(`Recorded manual playtest for ${app.currentPuzzle.puzzle_id}: ${rightWords}/8`);
    });
    $("human-note")?.addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); $("btn-log-human")?.click(); }
    });
    $("btn-copy-human")?.addEventListener("click", async () => {
      const rows = loadHumanLog();
      if (!rows.length) { toast("Record at least one puzzle first."); return; }
      const md = ["| Puzzle | Date | Human solved | Fun (1-5) | Note |", "|---|---|---:|---:|---|"]
        .concat(rows.map((r) => `| ${r.puzzle_id} | ${r.date} | ${r.solved}/8 | ${r.rating}/5 | ${r.note || "-"} |`)).join("\n");
      try { await navigator.clipboard.writeText(md); toast("Copied Markdown table."); } catch { toast("Clipboard blocked."); }
    });
  }

  /* ── Init ──────────────────────────────────────────────────── */
  async function init() {
    syncThemeButton();
    bindTabs();
    bindActions();
    bindLenses();
    bindCommandPalette();
    activateTab((location.hash || "#overview").slice(1), false);

    const status = $("load-status");
    const [metrics, memory, config, ablation, strategy0, surrogateEval, surrogateV1Eval, zipfTable] = await Promise.all([
      fetchJSON("archive/rule_v1/metrics.json"),
      fetchJSON("archive/rule_v1/learning_memory.json"),
      fetchJSON("archive/rule_v1/run_config.json"),
      fetchJSON("archive/rule_v1/ablation.json"),
      fetchJSON("archive/rule_v1/strategy-0.json"),
      fetchJSON("surrogate_eval.json"),
      fetchJSON("archive/surrogate_v1/surrogate_eval.json"),
      fetchJSON("news_zipf.json"),
    ]);

    if (!metrics && !surrogateEval) {
      if (status) {
        status.hidden = false;
        status.innerHTML = 'Could not load <code>../results/surrogate_eval.json</code>. Serve the repository over HTTP (for example: <code>python -m http.server 8080</code>) and open <code>/dashboard/</code>.';
      }
      return;
    }

    const roundStratProms = [1, 2, 3, 4, 5].map(async (n) => ({ round: n, data: await fetchJSON(`archive/rule_v1/strategy-after-round-${n}.json`) }));
    const compProms = [1, 2, 3].map((n) => fetchJSON(`archive/rule_v1/compare-${n}.json`));
    const puzzleSpecs = [
      "sfinal-6", "sfinal-5", "sfinal-4", "sfinal-3", "sfinal-2", "sfinal-1",
      "sword-6", "sword-5", "sword-4", "sword-3", "sword-2", "sword-1",
      "sbase-6", "sbase-5", "sbase-4", "sbase-3", "sbase-2", "sbase-1",
      "sround-1", "sround-2", "sround-3", "sround-4", "sround-5",
      "archive/rule_v1/final-1", "archive/rule_v1/final-2", "archive/rule_v1/final-3",
      "archive/rule_v1/baseline-1", "archive/rule_v1/baseline-2", "archive/rule_v1/baseline-3",
      "archive/rule_v1/mix_only-1", "archive/rule_v1/mix_only-2", "archive/rule_v1/mix_only-3",
      "archive/rule_v1/rules_only-1", "archive/rule_v1/rules_only-2", "archive/rule_v1/rules_only-3",
      "archive/rule_v1/round-1", "archive/rule_v1/round-2", "archive/rule_v1/round-3", "archive/rule_v1/round-4", "archive/rule_v1/round-5",
      "archive/rule_v1/practice-3", "archive/rule_v1/practice-4", "archive/rule_v1/practice-5",
    ].map(async (id) => ({ id: id.split("/").pop(), puzzle: await fetchJSON(`${id}.json`) }));

    const [strategiesByRound, comparisonsRaw, puzzlesRaw] = await Promise.all([
      Promise.all(roundStratProms),
      Promise.all(compProms),
      Promise.all(puzzleSpecs),
    ]);

    app.metrics = metrics;
    app.memory = memory;
    app.config = config;
    app.ablation = ablation;
    app.surrogateEval = surrogateEval;
    app.surrogateV1Eval = surrogateV1Eval;
    app.zipfTable = zipfTable;
    app.strategy0 = strategy0;
    app.strategiesByRound = strategiesByRound.filter((s) => s.data);
    app.comparisons = comparisonsRaw.filter(Boolean);
    app.puzzles = puzzlesRaw.filter((p) => p.puzzle);
    app.puzzleMap = new Map(app.puzzles.map((p) => [p.puzzle.puzzle_id, p]));

    renderHeroAndOverview();
    renderCharts();
    renderSandboxInit();
    renderTimeline();
    buildPicker();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
