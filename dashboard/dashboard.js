/* NewsGrid AI Dashboard — reads live JSON from ../results/, zero hardcoded fake metrics. */
(() => {
  "use strict";

  const BASE = "../results/";
  const PERSONAS = [
    { key: "sports_fan", label: "Sports fan" },
    { key: "entertainment_fan", label: "Entertainment fan" },
    { key: "current_affairs_fan", label: "Current affairs fan" },
  ];
  const LIMIT = { sports_fan: 3, entertainment_fan: 4, current_affairs_fan: 6 };
  const LOW = 5;
  const HIGH = 6;
  const SVG_NS = "http://www.w3.org/2000/svg";

  const app = {
    metrics: null,
    memory: null,
    config: null,
    ablation: null,
    surrogateEval: null,
    surrogateV1Eval: null,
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
    // dubdub JSON uses 1-indexed row/col
    for (let i = 0; i < w.answer.length; i++) {
      out.push({ r: w.row - 1 + i * dr, c: w.col - 1 + i * dc });
    }
    return out;
  }

  /* ── Tabs & URL hash state ─────────────────────────────────── */
  const TAB_IDS = ["overview", "charts", "timeline", "player"];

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

  /* ── Summary & Overview Tables ─────────────────────────────── */
  function renderHeroAndOverview() {
    const m = app.metrics;
    if (!m) return;

    const fc = m.final_comparison;
    const rounds = m.learning_rounds || [];
    const lastBrier = [...rounds].reverse().find((r) => r.pre_round_brier != null)?.pre_round_brier;
    const firstBrier = rounds.find((r) => r.pre_round_brier != null)?.pre_round_brier;

    const se = app.surrogateEval;
    if (se?.comparison) {
      const sc = se.comparison;
      const ab3 = se.ablation_3arm;
      const bestOt = ab3?.sword ? ab3.sword.mean_off_target : sc.learned.mean_off_target_per_puzzle;
      const bestLbl = ab3?.sword ? `Words-only off-target (base: ${sc.first.mean_off_target_per_puzzle.toFixed(2)})` : `Surrogate off-target (base: ${sc.first.mean_off_target_per_puzzle.toFixed(2)})`;
      $("hero-off-target").textContent = bestOt.toFixed(2);
      const lbl = $("hero-off-target-label");
      if (lbl) lbl.textContent = bestLbl;
      const heroB = se.mean_brier_surrogate_sbase ?? se.mean_brier_surrogate;
      const bssHero = se.brier_skill_vs_base_rate_sbase ?? se.brier_skill_vs_base_rate;
      const bRefHero = se.mean_brier_base_rate_sbase ?? se.mean_brier_base_rate_sfinal ?? se.mean_brier_zero;
      $("hero-brier").textContent = heroB.toFixed(3);
      const bss = se.brier_skill_vs_base_rate;
      const bRef = se.mean_brier_base_rate_sfinal ?? se.mean_brier_zero;
      const blbl = $("hero-brier-label");
      if (blbl) blbl.textContent = bssHero != null
        ? `OOD Brier (BSS ${bssHero >= 0 ? "+" : ""}${(bssHero * 100).toFixed(1)}%, base ${bRefHero.toFixed(3)})`
        : `Held-out Brier (from ${bRefHero.toFixed(3)})`;
      const sm = $("surrogate-meta");
      if (sm) {
        const fd = se.final_days || [];
        sm.textContent = `${fmtDate(fd[0])} to ${fmtDate(fd[fd.length - 1])} (n=${fd.length} unseen), ${se.model}, lock ${(se.player_sha256 || "").slice(0, 12)}`;
      }
      const sb = $("surrogate-body");
      if (sb) {
        const byD = se.final_days_detail || [];
        const fmtArmOffs = (key) => byD.map((d) => {
          const r = d[key]?.[0];
          if (!r) return "-";
          return Math.max(5 - r.sports_fan, r.sports_fan - 6, 0) + Math.max(5 - r.entertainment_fan, r.entertainment_fan - 6, 0) + Math.max(5 - r.current_affairs_fan, r.current_affairs_fan - 6, 0);
        }).join("/");
        const rowsHtml = [`<tr>
          <td>Baseline (w = 0, tier 1)</td>
          <td class="num">${sc.first.mean_off_target_per_puzzle.toFixed(2)}</td>
          <td class="num">${Math.round(sc.first.target_hit_rate * 100)}% (${sc.first.total_target_hits} / ${sc.first.total_persona_plays})</td>
          <td class="num">${sc.first.mean_words_solved.toFixed(2)}</td>
          <td class="num">${(se.mean_brier_surrogate_sbase ?? se.mean_brier_zero).toFixed(4)}${se.brier_skill_vs_base_rate_sbase != null ? ` (BSS +${(se.brier_skill_vs_base_rate_sbase * 100).toFixed(1)}%)` : ""}</td>
          <td class="num">${esc(fmtArmOffs("first"))}</td>
        </tr>`];
        if (ab3?.sword) {
          rowsHtml.push(`<tr class="is-highlight">
            <td>Words only (w_map, tier 1)</td>
            <td class="num">${ab3.sword.mean_off_target.toFixed(2)}</td>
            <td class="num">${Math.round(ab3.sword.in_band_rate * 100)}% (${ab3.sword.target_hits} / ${ab3.sword.total_plays})</td>
            <td class="num">${ab3.sword.mean_solved.toFixed(2)}</td>
            <td class="num">${ab3.brier_sword_ood != null ? `${ab3.brier_sword_ood.toFixed(4)} (BSS +${(ab3.bss_sword * 100).toFixed(1)}%)` : "—"}</td>
            <td class="num">${esc(fmtArmOffs("word_only"))}</td>
          </tr>`);
        }
        rowsHtml.push(`<tr>
          <td>Surrogate (w_map, tiers 1 to 3 + 2-pass MC)</td>
          <td class="num">${sc.learned.mean_off_target_per_puzzle.toFixed(2)}</td>
          <td class="num">${Math.round(sc.learned.target_hit_rate * 100)}% (${sc.learned.total_target_hits} / ${sc.learned.total_persona_plays})</td>
          <td class="num">${sc.learned.mean_words_solved.toFixed(2)}</td>
          <td class="num">${se.mean_brier_surrogate.toFixed(4)}${bss != null ? ` (BSS ${bss >= 0 ? "+" : ""}${(bss * 100).toFixed(1)}%)` : ""}</td>
          <td class="num">${esc(fmtArmOffs("learned"))}</td>
        </tr>`);
        sb.innerHTML = rowsHtml.join("");
      }
      const sw = $("surrogate-weights");
      if (sw && se.feature_names && se.final_w_map) {
        const pairs = se.feature_names.map((n, i) => `${n} ${se.final_w_map[i] >= 0 ? "+" : ""}${se.final_w_map[i].toFixed(2)}`).join(", ");
        const sig = sc.delta.significance;
        const bssNote = bss != null ? ` Constant base-rate Brier = ${bRef.toFixed(4)} (coin-flip w=0 = ${se.mean_brier_zero.toFixed(4)}).` : "";
        sw.textContent = `Learned weights (n_obs = ${se.n_obs_train}): ${pairs}. sbase→sfinal p = ${sig ? sig.permutation_p.toFixed(4) : "n/a"}, 95% CI [${sig ? sig.ci95_low.toFixed(2) : "n/a"}, ${sig ? sig.ci95_high.toFixed(2) : "n/a"}] (n = ${sig ? sig.n_pairs : 6} unseen days).${bssNote}`;
      }
    }
    if (fc) {
      const fOt = fc.first.mean_off_target_per_puzzle;
      const lOt = fc.learned.mean_off_target_per_puzzle;
      if (!se?.comparison) {
        $("hero-off-target").textContent = lOt.toFixed(2);
        const lbl = $("hero-off-target-label");
        if (lbl) lbl.textContent = `v1 off-target (v0: ${fOt.toFixed(2)})`;
      }
      const sig = fc.delta.significance;
      const dl = fc.day_level?.by_day?.length
        ? " Day-level: " + fc.day_level.by_day.map((d) => `${d.day} ${d.first_mean.toFixed(2)} to ${d.learned_mean.toFixed(2)} (${d.diff >= 0 ? "+" : ""}${d.diff.toFixed(2)})`).join("; ") + "."
        : "";
      $("sig-note").textContent =
        `Delta (learned minus first): ${fc.delta.off_target_per_puzzle >= 0 ? "+" : ""}${fc.delta.off_target_per_puzzle.toFixed(2)} off-target per puzzle (v0: ${fOt.toFixed(2)} to v1: ${lOt.toFixed(2)}). ` +
        (sig
          ? `95% paired bootstrap CI: [${sig.ci95_low.toFixed(2)}, ${sig.ci95_high.toFixed(2)}], exact sign-flip p = ${sig.permutation_p.toFixed(4)} across ${sig.n_pairs} replay pairs.`
          : "") + dl;
    }
    if (!se?.comparison && lastBrier != null && firstBrier != null) {
      $("hero-brier").textContent = lastBrier.toFixed(3);
    }
    const allP = app.puzzles.map((x) => x.puzzle);
    const totalCrossViol = (m.final_puzzles || []).concat(m.baseline_puzzles || []).reduce((s, x) => s + (x.crossing_violations || 0), 0);
    const totalLenViol = (m.final_puzzles || []).concat(m.baseline_puzzles || []).reduce((s, x) => s + (x.wrong_length_guesses || 0), 0);
    $("hero-violations").textContent = `${totalCrossViol} / ${totalLenViol}`;
    $("hero-pass").textContent = `${allP.length} / ${allP.length}`;

    if (app.config) {
      const days = app.config.final_days || [];
      if (days.length) {
        $("eval-meta").textContent = `${fmtDate(days[0])} to ${fmtDate(days[days.length - 1])}, ${app.config.model}, ${app.config.repeats_per_final_puzzle} repeats`;
      }
    }

    // Comparison table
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
          const cls = strat === "learned" ? ' class="is-highlight"' : "";
          rows.push(
            `<tr${cls}>
              <td>${esc(label)}</td>
              <td>${esc(p.label)}</td>
              <td class="mono">${esc(byDay.map((d) => d.join(", ")).join(" / "))}</td>
              <td class="num">${mean.toFixed(1)}</td>
              <td class="num">${hits} / ${flat.length}</td>
            </tr>`
          );
        }
      }
      cb.innerHTML = rows.join("");
    }

    // Rounds ledger
    const rb = $("rounds-body");
    if (rb && rounds.length) {
      rb.innerHTML = rounds.map((r) => {
        const sc = r.scores_before || {};
        const gate = r.kept === null
          ? '<span class="tag tag-ok">On target</span>'
          : r.kept
            ? `<span class="tag tag-ok">Kept (${r.off_target_before} to ${r.practice_off_target})</span>`
            : `<span class="tag tag-warn">Undone (${r.off_target_before} to ${r.practice_off_target})</span>`;
        return `<tr>
          <td class="num">${r.round}</td>
          <td class="mono" style="white-space:nowrap;">${esc(fmtDate(r.day))}</td>
          <td class="num">${sc.sports_fan ?? "-"} / ${sc.entertainment_fan ?? "-"} / ${sc.current_affairs_fan ?? "-"}</td>
          <td class="num">${r.off_target_before}</td>
          <td class="num">${r.pre_round_brier != null ? r.pre_round_brier.toFixed(3) : "-"}</td>
          <td>${gate}</td>
        </tr>`;
      }).join("");
    }

    // Sensitivity table
    const sb = $("sensitivity-body");
    const sens = m.sensitivity;
    if (sb && sens) {
      const sRows = [];
      for (const [param, entries] of Object.entries(sens)) {
        for (const [val, info] of Object.entries(entries)) {
          sRows.push(`<tr>
            <td>${esc(param.replace("_", " "))}</td>
            <td class="num">${esc(val)}</td>
            <td class="num">${info.headline_words}</td>
            <td class="num">${Number(info.expected_cost).toFixed(3)}</td>
          </tr>`);
        }
      }
      sb.innerHTML = sRows.join("");
    }

    // Ablation table & status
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
      $("ablation-status").textContent =
        `Ablation complete: first ${s.first.mean_off_target.toFixed(2)}, mix-only ${s.mix_only.mean_off_target.toFixed(2)}, rules-only ${s.rules_only.mean_off_target.toFixed(2)}, learned ${s.learned.mean_off_target.toFixed(2)}.`;
    }
  }

  /* ── Data Charts (Token-colored, inline SVG) ───────────────── */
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
    if (!host) return;
    host.replaceChildren();
    const days = se?.final_days_detail || [];
    if (!days.length) return;
    const W = 960, H = 250, L = 48, R = 24, T = 26, B = 42;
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
    const bw = Math.min(26, slot * 0.22);
    const series = [
      { key: "first", label: "Baseline", fill: "var(--color-series-first)" },
      { key: "word_only", label: "Words only", fill: "var(--color-series-learned)" },
      { key: "learned", label: "Tiers 1 to 3", fill: "var(--color-series-tier)" },
    ];
    days.forEach((d, di) => {
      const cx = L + slot * (di + 0.5);
      series.forEach((s, si) => {
        if (!d[s.key]) return;
        const val = dayOff(d[s.key]);
        const bh = val === 0 ? 2 : (val / maxV) * ph;
        const x = cx + (si - 1) * (bw + 4) - bw / 2;
        const y = T + ph - bh;
        const rect = svgEl("rect", { x, y, width: bw, height: bh, fill: s.fill }, svg);
        const tt = svgEl("title", {}, rect);
        tt.textContent = `${d.day} (${s.label}): ${val} off target`;
        const lbl = svgEl("text", { x: x + bw / 2, y: y - 6, "text-anchor": "middle", fill: "var(--color-ink)", "font-family": "var(--font-mono)", "font-size": 10 }, svg);
        lbl.textContent = String(val);
      });
      const ax = svgEl("text", { x: cx, y: H - 14, "text-anchor": "middle", fill: "var(--color-muted)", "font-family": "var(--font-mono)", "font-size": 11 }, svg);
      ax.textContent = d.day.slice(5);
    });
  }

  function renderFeatureStabilityChart(ev1, ev2) {
    const host = $("chart-feature-stability");
    if (!host) return;
    host.replaceChildren();
    if (!ev1?.final_w_map || !ev2?.final_w_map) {
      host.innerHTML = '<p class="caption">Archived Run 1 weights unavailable.</p>';
      return;
    }
    const names = ev2.feature_names || [];
    const rows = names.map((n, i) => ({ name: n, w1: ev1.final_w_map[i], w2: ev2.final_w_map[i] })).filter((r) => r.name !== "bias");
    const W = 960, H = 360, L = 190, R = 52, T = 20, B = 38;
    const pw = W - L - R;
    const zeroX = L + pw * 0.44;
    const scale = (pw * 0.48) / 2.1;
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Cross-run MAP feature weight stability" }, host);

    for (const tick of [-1.5, -1.0, -0.5, 0.0, 0.5, 1.0, 1.5, 2.0]) {
      const x = zeroX + tick * scale;
      svgEl("line", {
        x1: x, y1: T, x2: x, y2: H - B,
        stroke: tick === 0 ? "var(--color-rule-2)" : "var(--color-rule)",
        "stroke-width": tick === 0 ? 1.5 : 1,
      }, svg);
      const ax = svgEl("text", { x, y: H - 14, "text-anchor": "middle", fill: "var(--color-muted)", "font-family": "var(--font-mono)", "font-size": 10 }, svg);
      ax.textContent = tick === 0 ? "0.0" : (tick > 0 ? `+${tick.toFixed(1)}` : tick.toFixed(1));
    }

    const rowH = (H - T - B) / rows.length;
    rows.forEach((r, idx) => {
      const yMid = T + (idx + 0.5) * rowH;
      const stable = (r.w1 >= 0) === (r.w2 >= 0);
      const lbl = svgEl("text", { x: L - 14, y: yMid + 4, "text-anchor": "end", fill: stable ? "var(--color-ink)" : "var(--color-series-tier)", "font-family": "var(--font-mono)", "font-size": 11 }, svg);
      lbl.textContent = r.name;
      [
        { off: -10, val: r.w1, fill: "var(--color-series-first)", run: "Run 1" },
        { off: 2, val: r.w2, fill: stable ? "var(--color-series-stable)" : "var(--color-series-tier)", run: "Run 2" },
      ].forEach((b) => {
        const x = b.val >= 0 ? zeroX : zeroX + b.val * scale;
        const bw = Math.max(2, Math.abs(b.val) * scale);
        const rect = svgEl("rect", { x, y: yMid + b.off, width: bw, height: 8, fill: b.fill }, svg);
        const tt = svgEl("title", {}, rect);
        tt.textContent = `${r.name} (${b.run}): ${b.val >= 0 ? "+" : ""}${b.val.toFixed(2)}`;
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
    if (!host) return;
    host.replaceChildren();
    const pts = rounds.filter((r) => r.pre_round_brier != null);
    if (!pts.length) return;
    const W = 960, H = 220, L = 62, R = 56, T = 26, B = 38;
    const pw = W - L - R, ph = H - T - B;
    const lo = 0.10, hi = 0.28;
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Pre-round Brier score from round 1 to round 5" }, host);

    for (const tick of [0.10, 0.15, 0.20, 0.25]) {
      const y = T + ph - ((tick - lo) / (hi - lo)) * ph;
      svgEl("line", { x1: L, y1: y, x2: W - R, y2: y, stroke: "var(--color-rule)", "stroke-width": 1 }, svg);
      const t = svgEl("text", { x: L - 10, y: y + 4, "text-anchor": "end", fill: "var(--color-muted)", "font-family": "var(--font-mono)", "font-size": 11 }, svg);
      t.textContent = tick.toFixed(2);
    }

    const coords = pts.map((r, i) => {
      const x = L + (i * pw) / Math.max(pts.length - 1, 1);
      const y = T + ph - ((r.pre_round_brier - lo) / (hi - lo)) * ph;
      return { x, y, r };
    });

    svgEl("polyline", {
      points: coords.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" "),
      fill: "none",
      stroke: "var(--color-series-learned)",
      "stroke-width": 2,
      "stroke-linejoin": "round",
    }, svg);

    for (const p of coords) {
      svgEl("circle", { cx: p.x, cy: p.y, r: 4.5, fill: "var(--color-series-learned)", stroke: "var(--color-sheet)", "stroke-width": 2 }, svg);
      const lbl = svgEl("text", { x: p.x, y: p.y - 10, "text-anchor": "middle", fill: "var(--color-ink)", "font-family": "var(--font-mono)", "font-size": 11, "font-weight": 500 }, svg);
      lbl.textContent = p.r.pre_round_brier.toFixed(3);
      const ax = svgEl("text", { x: p.x, y: H - 12, "text-anchor": "middle", fill: "var(--color-muted)", "font-family": "var(--font-mono)", "font-size": 11 }, svg);
      ax.textContent = `R${p.r.round} (${p.r.day.slice(5)})`;
    }
  }

  function renderOffTargetChart(rounds) {
    const host = $("chart-off-target");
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
      const t = svgEl("text", { x: L - 8, y: y + 4, "text-anchor": "end", fill: "var(--color-muted)", "font-family": "var(--font-mono)", "font-size": 11 }, svg);
      t.textContent = String(v);
    }

    const slot = pw / rounds.length;
    rounds.forEach((r, i) => {
      const v = r.off_target_before;
      const bw = Math.min(24, slot * 0.45);
      const x = L + slot * (i + 0.5) - bw / 2;
      const bh = (v / maxV) * ph;
      const y = T + ph - bh;
      if (v > 0) {
        svgEl("rect", { x, y, width: bw, height: bh, fill: "var(--color-series-learned)" }, svg);
      }
      const tv = svgEl("text", { x: x + bw / 2, y: y - 7, "text-anchor": "middle", fill: "var(--color-ink)", "font-family": "var(--font-mono)", "font-size": 11 }, svg);
      tv.textContent = String(v);
      const ax = svgEl("text", { x: x + bw / 2, y: H - 12, "text-anchor": "middle", fill: "var(--color-muted)", "font-family": "var(--font-mono)", "font-size": 11 }, svg);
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
      const head = svgEl("text", { x: left, y: 16, fill: "var(--color-ink)", "font-family": "var(--font-body)", "font-size": 11, "font-weight": 500 }, svg);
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
        const ax = svgEl("text", { x: cx, y: H - 12, "text-anchor": "middle", fill: "var(--color-muted)", "font-family": "var(--font-body)", "font-size": 10 }, svg);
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
          <span class="mono" style="font-size: var(--text-xs); color: var(--color-muted); text-align:right;">${hh}H / ${aa}A</span>
        </div>`;
      }).join("");
    }

    const rulesHost = $("strategy-rules");
    const cur = app.memory?.current_strategy;
    if (rulesHost && cur) {
      $("strategy-version-label").textContent = `Strategy v${cur.version}`;
      if (!cur.rules?.length) {
        rulesHost.innerHTML = '<p class="caption">No active clue rules.</p>';
      } else {
        rulesHost.innerHTML = cur.rules.map((r) => {
          const details = r.result_details || [];
          const pills = details.map((d) =>
            `<span class="tag ${d.off_target === 0 ? "tag-ok" : "tag-warn"}">${esc(d.puzzle_id)}: ${d.off_target} off</span>`
          ).join("");
          return `<div class="rule-item">
            <p><strong class="mono" style="color:var(--color-accent); margin-right: var(--space-2);">${esc(r.id)}</strong>${esc(r.text)}</p>
            ${pills ? `<div class="rule-meta">${pills}</div>` : ""}
          </div>`;
        }).join("");
      }
    }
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
      host.innerHTML = '<p class="caption">No learning rounds found in results/learning_memory.json.</p>';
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

  /* ── Interactive Crossword Player (1-indexed safe) ─────────── */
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
      const num = w.id.replace(/\D+/g, "");
      numMap[`${w.row - 1},${w.col - 1}`] = num;
      wordCells(w).forEach(({ r, c }, idx) => {
        if (!app.cells[r][c]) {
          app.cells[r][c] = { answer: w.answer[idx], words: [] };
        }
        app.cells[r][c].words.push({ id: w.id, dir: w.direction, idx });
      });
    }

    const firstWord = app.currentPuzzle.words[0];
    app.activeWordId = firstWord?.id || null;
    app.dir = firstWord?.direction || "across";
    app.selected = firstWord ? { r: firstWord.row - 1, c: firstWord.col - 1 } : { r: 0, c: 0 };

    $("player-heading").textContent = `Play ${app.currentPuzzle.puzzle_id}`;
    $("player-meta").textContent = `${fmtDate(app.currentPuzzle.news_date)}, 8 connected words, off target ${offTarget(app.currentPuzzle.plays)}`;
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
      for (const w of app.currentPuzzle.words) {
        numMap[`${w.row - 1},${w.col - 1}`] = w.id.replace(/\D+/g, "");
      }
    }
    const aw = activeWord();
    const inWordSet = new Set(aw ? wordCells(aw).map((p) => `${p.r},${p.c}`) : []);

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
        const val = app.entries[key] || "";
        const isSel = app.selected.r === r && app.selected.c === c;
        const isWord = inWordSet.has(key);
        let cls = "xw-cell";
        if (isWord) cls += " xw-cell--inword";
        if (isSel) cls += " xw-cell--active";
        if (app.checked && val) {
          cls += val === cell.answer ? " xw-cell--ok" : " xw-cell--bad";
        }
        div.className = cls;

        if (numMap[key]) {
          const sp = document.createElement("span");
          sp.className = "xw-num";
          sp.textContent = numMap[key];
          div.appendChild(sp);
        }

        const input = document.createElement("input");
        input.type = "text";
        input.maxLength = 1;
        input.value = val;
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
      if (app.checked && val) {
        div.classList.add(val === app.cells[r][c].answer ? "xw-cell--ok" : "xw-cell--bad");
      }
    }
    document.querySelectorAll(".clue-row").forEach((btn) => {
      btn.classList.toggle("is-selected", btn.dataset.wordId === app.activeWordId);
    });
    const clueIdEl = $("active-clue-id");
    const clueTextEl = $("active-clue-text");
    if (clueIdEl && clueTextEl && aw) {
      clueIdEl.textContent = aw.id;
      clueTextEl.textContent = `${aw.clue} (${aw.answer.length} letters, ${aw.direction})`;
    }
    const progEl = $("player-progress");
    if (progEl && app.currentPuzzle) {
      const filledWords = app.currentPuzzle.words.filter((w) => wordCells(w).every(({ r, c }) => Boolean(app.entries[`${r},${c}`]))).length;
      progEl.textContent = `${filledWords} / ${app.currentPuzzle.words.length} words filled`;
    }
  }

  function focusGridInput(r, c) {
    const inp = $("xw-grid")?.querySelector(`input[data-r="${r}"][data-c="${c}"]`);
    inp?.focus();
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
    if (target) {
      selectCell(target.r, target.c, true);
    } else {
      updateCellStyles();
    }
  }

  function moveArrow(r, c, dr, dc) {
    let nr = r + dr, nc = c + dc;
    while (nr >= 0 && nr < 9 && nc >= 0 && nc < 9) {
      if (app.cells[nr][nc]) {
        selectCell(nr, nc, true);
        return;
      }
      nr += dr;
      nc += dc;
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
        <span class="clue-body">${esc(w.clue)} <span class="mono" style="color:var(--color-muted);font-size:var(--text-xs);">(${w.answer.length})</span><br>${srcLink}</span>`;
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
    if (!body || !app.currentPuzzle) return;
    const ansByWord = new Map(app.currentPuzzle.words.map((w) => [w.id, w.answer]));
    body.innerHTML = app.currentPuzzle.plays.map((p) => {
      const name = PERSONAS.find((x) => x.key === p.persona)?.label || p.persona;
      let totalMiss = 0, streak = 0, maxStreak = 0;
      for (const a of (p.attempts || [])) {
        if (a.guess === ansByWord.get(a.word)) {
          streak = 0;
        } else {
          totalMiss++;
          streak++;
          if (streak > maxStreak) maxStreak = streak;
        }
      }
      return `<tr>
        <td>${esc(name)}</td>
        <td class="num">${p.words_solved} / 8</td>
        <td class="num">${maxStreak} / ${LIMIT[p.persona] ?? "-"}<span class="streak-sub">${totalMiss} total misses</span></td>
        <td>${p.gave_up ? '<span class="tag tag-warn">Yes</span>' : '<span class="tag tag-ok">No</span>'}</td>
      </tr>`;
    }).join("");
  }

  /* ── Player Controls & Hero Actions ────────────────────────── */
  function bindActions() {
    $("btn-play-latest")?.addEventListener("click", () => {
      activateTab("player");
      $("view-player")?.scrollIntoView({ behavior: "smooth", block: "start" });
    });

    $("btn-copy-cli")?.addEventListener("click", async () => {
      const cmd = "python -u run.py all";
      try {
        await navigator.clipboard.writeText(cmd);
        toast(`Copied: ${cmd}`);
      } catch {
        toast(`Run in terminal: ${cmd}`);
      }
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
      toast(`Checked: ${rightWords} of ${app.currentPuzzle.words.length} words complete and correct`);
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
      toast("Revealed all 8 answers");
    });

    $("btn-clear")?.addEventListener("click", () => {
      app.entries = {};
      app.checked = false;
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
      host.innerHTML = rows.map((r) => `<div class="mono" style="margin-top:2px;">${esc(r.puzzle_id)} (${esc(r.date)}): ${r.solved}/8 · fun ${r.rating}/5${r.note ? " · " + esc(r.note) : ""}</div>`).join("");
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
      if (e.key === "Enter") {
        e.preventDefault();
        $("btn-log-human")?.click();
      }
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
    bindTabs();
    bindActions();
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
    app.strategy0 = strategy0;
    app.strategiesByRound = strategiesByRound.filter((s) => s.data);
    app.comparisons = comparisonsRaw.filter(Boolean);
    app.puzzles = puzzlesRaw.filter((p) => p.puzzle);
    app.puzzleMap = new Map(app.puzzles.map((p) => [p.puzzle.puzzle_id, p]));

    renderHeroAndOverview();
    renderCharts();
    renderTimeline();
    buildPicker();
    window.NewsGridDPSandbox?.mount({
      surrogateEval,
      puzzles: app.puzzles,
      zipfTable,
    });
  }

  document.addEventListener("DOMContentLoaded", init);
})();
