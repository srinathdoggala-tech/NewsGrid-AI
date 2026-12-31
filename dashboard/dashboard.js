// NewsGrid AI Dashboard — Main Application Logic
// Loads data from results/ and renders interactive visualizations

(function() {
  'use strict';

  // ============================================================
  // Data Loading
  // ============================================================
  const BASE_PATH = '../results/';

  async function loadJSON(filename) {
    try {
      const response = await fetch(BASE_PATH + filename);
      if (!response.ok) throw new Error(`Failed to load ${filename}`);
      return await response.json();
    } catch (e) {
      console.warn(`Could not load ${filename}:`, e.message);
      return null;
    }
  }

  async function loadText(filename) {
    try {
      const response = await fetch(BASE_PATH + filename);
      if (!response.ok) throw new Error(`Failed to load ${filename}`);
      return await response.text();
    } catch (e) {
      console.warn(`Could not load ${filename}:`, e.message);
      return null;
    }
  }

  // ============================================================
  // State
  // ============================================================
  let state = {
    rounds: [],
    comparisons: [],
    ablation: null,
    finalPuzzles: [],
    baselinePuzzles: [],
    strategy: null,
    learningMemory: null,
    runConfig: null,
  };

  let currentPuzzle = null;
  let puzzleGrid = [];
  let selectedCell = null;
  let selectedDirection = 'across'; // 'across' or 'down'
  let userAnswers = {};

  // ============================================================
  // Utility Functions
  // ============================================================
  function el(id) { return document.getElementById(id); }
  function qsel(sel) { return document.querySelector(sel); }
  function qselAll(sel) { return document.querySelectorAll(sel); }

  function showToast(message, type = 'info') {
    const toast = el('toast');
    toast.textContent = message;
    toast.className = 'toast ' + type;
    toast.classList.add('show');
    setTimeout(() => toast.classList.remove('show'), 3000);
  }

  function formatDate(dateStr) {
    const d = new Date(dateStr + 'T00:00:00');
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
  }

  function scoreToPersona(plays, persona) {
    const p = plays.find(x => x.persona === persona);
    return p ? p.words_solved : 0;
  }

  function offTarget(plays) {
    const LIMIT = { sports_fan: 3, entertainment_fan: 4, current_affairs_fan: 6 };
    let total = 0;
    for (const p of plays) {
      const target = 5.5; // midpoint of 5-6
      total += Math.abs(p.words_solved - target);
    }
    return Math.round(total);
  }

  // ============================================================
  // Chart Rendering (SVG)
  // ============================================================
  const CHART_W = 760;
  const CHART_H = 320;
  const TOP = 60;
  const BOTTOM = 260;
  const LEFT = 60;
  const RIGHT = 50;
  const PLOT_W = CHART_W - LEFT - RIGHT;
  const PLOT_H = BOTTOM - TOP;

  const COLORS = {
    sports: '#38bdf8',
    entertainment: '#fbbf24',
    current_affairs: '#34d399',
    first: '#f47230',
    learned: '#257de0',
    grid: '#e2e8f0',
    text: '#475569',
    textDark: '#0f172a',
    targetBand: '#e3f3e6',
  };

  const PERSONAS = [
    { key: 'sports_fan', label: 'Sports Fan', color: COLORS.sports },
    { key: 'entertainment_fan', label: 'Entertainment Fan', color: COLORS.entertainment },
    { key: 'current_affairs_fan', label: 'Current Affairs Fan', color: COLORS.current_affairs },
  ];

  function solvedY(n) {
    return BOTTOM - n * PLOT_H / 8;
  }

  function createSVG(width, height) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
    svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
    svg.setAttribute('width', width);
    svg.setAttribute('height', height);
    svg.setAttribute('role', 'img');
    svg.style.fontFamily = 'Inter, Segoe UI, Arial, sans-serif';
    return svg;
  }

  function svgText(svg, x, y, text, opts = {}) {
    const el = document.createElementNS('http://www.w3.org/2000/svg', 'text');
    el.setAttribute('x', x);
    el.setAttribute('y', y);
    el.setAttribute('font-size', opts.size || 12);
    el.setAttribute('fill', opts.color || COLORS.text);
    el.setAttribute('text-anchor', opts.anchor || 'middle');
    el.setAttribute('font-weight', opts.weight || 'normal');
    el.textContent = text;
    svg.appendChild(el);
    return el;
  }

  function svgLine(svg, x1, y1, x2, y2, opts = {}) {
    const el = document.createElementNS('http://www.w3.org/2000/svg', 'line');
    el.setAttribute('x1', x1);
    el.setAttribute('y1', y1);
    el.setAttribute('x2', x2);
    el.setAttribute('y2', y2);
    el.setAttribute('stroke', opts.color || COLORS.grid);
    el.setAttribute('stroke-width', opts.width || 1);
    svg.appendChild(el);
    return el;
  }

  function svgRect(svg, x, y, w, h, opts = {}) {
    const el = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
    el.setAttribute('x', x);
    el.setAttribute('y', y);
    el.setAttribute('width', w);
    el.setAttribute('height', h);
    if (opts.fill) el.setAttribute('fill', opts.fill);
    if (opts.stroke) el.setAttribute('stroke', opts.stroke);
    if (opts.rx) el.setAttribute('rx', opts.rx);
    svg.appendChild(el);
    return el;
  }

  function svgCircle(svg, cx, cy, r, opts = {}) {
    const el = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
    el.setAttribute('cx', cx);
    el.setAttribute('cy', cy);
    el.setAttribute('r', r);
    if (opts.fill) el.setAttribute('fill', opts.fill);
    if (opts.stroke) el.setAttribute('stroke', opts.stroke);
    if (opts['stroke-width']) el.setAttribute('stroke-width', opts['stroke-width']);
    svg.appendChild(el);
    return el;
  }

  function svgPolyline(svg, points, opts = {}) {
    const el = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
    el.setAttribute('points', points.map(p => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(' '));
    if (opts.fill) el.setAttribute('fill', opts.fill);
    if (opts.stroke) el.setAttribute('stroke', opts.stroke);
    if (opts['stroke-width']) el.setAttribute('stroke-width', opts['stroke-width']);
    if (opts['stroke-linejoin']) el.setAttribute('stroke-linejoin', opts['stroke-linejoin']);
    svg.appendChild(el);
    return el;
  }

  function svgPath(svg, d, opts = {}) {
    const el = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    el.setAttribute('d', d);
    if (opts.fill) el.setAttribute('fill', opts.fill);
    if (opts.stroke) el.setAttribute('stroke', opts.stroke);
    if (opts['stroke-width']) el.setAttribute('stroke-width', opts['stroke-width']);
    svg.appendChild(el);
    return el;
  }

  // Chart: Words Solved per Round
  function renderSolvedChart(rounds) {
    const svg = createSVG(CHART_W, CHART_H);
    const n = rounds.length;

    // Background
    svgRect(svg, 0, 0, CHART_W, CHART_H, { fill: '#ffffff' });

    // Title area
    svgText(svg, 20, 28, 'Words Solved in Each Round', { size: 16, weight: '700', color: COLORS.textDark, anchor: 'start' });
    svgText(svg, 20, 46, `Out of 8. Green band = target (5 or 6). Each round uses a different day's news.`, { size: 11, color: COLORS.text, anchor: 'start' });

    // Panels per persona
    const panelW = 220;
    const panelGap = 20;
    const startX = 40;

    PERSONAS.forEach((persona, pi) => {
      const left = startX + pi * (panelW + panelGap);

      // Target band
      svgRect(svg, left, solvedY(6.5), panelW, solvedY(4.5) - solvedY(6.5), { fill: COLORS.targetBand });

      // Y axis lines & labels
      [0, 2, 4, 6, 8].forEach(v => {
        svgLine(svg, left, solvedY(v), left + panelW, solvedY(v));
        svgText(svg, left - 6, solvedY(v) + 4, v, { size: 10, anchor: 'end' });
      });

      // Persona label
      svgText(svg, left, 56, persona.label, { size: 12, weight: '700', color: COLORS.textDark, anchor: 'start' });

      // Data line
      const points = rounds.map((r, i) => {
        const x = left + 15 + i * (panelW - 30) / Math.max(n - 1, 1);
        const y = solvedY(scoreToPersona(r.plays, persona.key));
        return [x, y];
      });

      svgPolyline(svg, points, { stroke: persona.color, 'stroke-width': 2.5, 'stroke-linejoin': 'round', fill: 'none' });

      // Dots
      points.forEach(([x, y], i) => {
        svgCircle(svg, x, y, 4.5, { fill: persona.color, stroke: '#ffffff', 'stroke-width': 2 });
        svgText(svg, x, BOTTOM + 16, i + 1, { size: 10, anchor: 'middle' });
      });

      svgText(svg, left + panelW / 2, BOTTOM + 32, 'Round', { size: 10, color: COLORS.text, anchor: 'middle' });
    });

    // Legend
    const legendY = CHART_H - 30;
    PERSONAS.forEach((p, i) => {
      const lx = 320 + i * 180;
      svgCircle(svg, lx, legendY, 5, { fill: p.color });
      svgText(svg, lx + 10, legendY + 4, p.label, { size: 11, anchor: 'start', color: COLORS.text });
    });

    return svg;
  }

  // Chart: Off Target per Round
  function renderOffTargetChart(rounds) {
    const svg = createSVG(CHART_W, CHART_H);
    const n = rounds.length;
    const values = rounds.map(r => offTarget(r.plays));
    const maxVal = Math.max(4, ...values);
    const slot = PLOT_W / n;

    svgRect(svg, 0, 0, CHART_W, CHART_H, { fill: '#ffffff' });
    svgText(svg, 20, 28, 'Words Off Target in Each Round', { size: 16, weight: '700', color: COLORS.textDark, anchor: 'start' });
    svgText(svg, 20, 46, 'How far the three personas were from 5–6, added up. Lower is better; 0 is perfect.', { size: 11, color: COLORS.text, anchor: 'start' });

    // Baseline
    svgLine(svg, LEFT, BOTTOM, CHART_W - RIGHT, BOTTOM);

    rounds.forEach((r, i) => {
      const val = values[i];
      const x = LEFT + slot * (i + 0.5);
      const y = BOTTOM - (val / maxVal) * PLOT_H;

      if (val > 0) {
        // Bar shape
        const bw = slot * 0.6;
        const barX = x - bw / 2;
        svgPath(svg, `M${barX},${BOTTOM} V${y + 4} q0,-4 4,-4 h${bw - 8} q4,0 4,4 V${BOTTOM} z`, { fill: COLORS.sports });
      }

      svgText(svg, x, y - 10, val, { size: 12, weight: '700', color: COLORS.textDark, anchor: 'middle' });
      svgText(svg, x, BOTTOM + 16, `R${i + 1}`, { size: 10, color: COLORS.textDark, anchor: 'middle' });
      svgText(svg, x, BOTTOM + 30, r.news_date || `Round ${i + 1}`, { size: 9, color: COLORS.text, anchor: 'middle' });
    });

    // Y axis
    [0, 1, 2, 3, 4].forEach(v => {
      if (v <= maxVal) {
        const y = BOTTOM - (v / maxVal) * PLOT_H;
        svgLine(svg, LEFT - 4, y, LEFT, y);
        svgText(svg, LEFT - 8, y + 4, v, { size: 10, anchor: 'end' });
      }
    });

    return svg;
  }

  // Chart: Comparison (First vs Learned)
  function renderComparisonChart(comparisons) {
    const svg = createSVG(CHART_W, CHART_H);

    svgRect(svg, 0, 0, CHART_W, CHART_H, { fill: '#ffffff' });
    svgText(svg, 20, 28, 'First Creator vs Learned Creator', { size: 16, weight: '700', color: COLORS.textDark, anchor: 'start' });
    svgText(svg, 20, 46, 'Each dot = one play (3 repeats × 3 days = 9 plays per condition). Green band = target (5 or 6).', { size: 11, color: COLORS.text, anchor: 'start' });

    const panelW = 220;
    const panelGap = 20;
    const startX = 40;

    PERSONAS.forEach((persona, pi) => {
      const left = startX + pi * (panelW + panelGap);

      // Target band
      svgRect(svg, left, solvedY(6.5), panelW, solvedY(4.5) - solvedY(6.5), { fill: COLORS.targetBand });

      // Y axis
      [0, 2, 4, 6, 8].forEach(v => {
        svgLine(svg, left, solvedY(v), left + panelW, solvedY(v));
        svgText(svg, left - 6, solvedY(v) + 4, v, { size: 10, anchor: 'end' });
      });

      svgText(svg, left, 56, persona.label, { size: 12, weight: '700', color: COLORS.textDark, anchor: 'start' });

      // First (orange) and Learned (blue) positions
      const firstX = left + 55;
      const learnedX = left + 165;

      ['first', 'learned'].forEach((cond, ci) => {
        const cx = ci === 0 ? firstX : learnedX;
        const color = ci === 0 ? COLORS.first : COLORS.learned;
        const plays = comparisons.flatMap(d => d[cond] || []).map(s => s[persona.key]);

        const counts = {};
        plays.forEach(v => { counts[v] = (counts[v] || 0) + 1; });

        Object.entries(counts).forEach(([solved, count]) => {
          const y = solvedY(parseInt(solved));
          const spread = Math.min(10, 80 / count);
          for (let i = 0; i < count; i++) {
            const dx = (i - (count - 1) / 2) * spread;
            svgCircle(svg, cx + dx, y, 5, { fill: color, stroke: '#ffffff', 'stroke-width': 1.5 });
          }
        });

        const onTarget = plays.filter(v => v >= 5 && v <= 6).length;
        svgText(svg, cx, BOTTOM + 16, cond === 'first' ? 'First' : 'Learned', { size: 11, weight: '600', color: color, anchor: 'middle' });
        svgText(svg, cx, BOTTOM + 30, `${onTarget} of ${plays.length} on target`, { size: 9, color: COLORS.text, anchor: 'middle' });
      });
    });

    return svg;
  }

  // ============================================================
  // Render Functions
  // ============================================================
  function renderRoundsTable() {
    const tbody = el('rounds-body');
    if (!tbody || !state.rounds.length) return;

    tbody.innerHTML = state.rounds.map((r, i) => {
      const scores = {};
      r.plays.forEach(p => { scores[p.persona] = p.words_solved; });
      const off = offTarget(r.plays);
      const kept = r.kept !== undefined ? r.kept : (off === 0 || !r.changes?.length);
      return `
        <tr>
          <td>${i + 1}</td>
          <td>${formatDate(r.day)}</td>
          <td>${scores.sports_fan ?? '—'}</td>
          <td>${scores.entertainment_fan ?? '—'}</td>
          <td>${scores.current_affairs_fan ?? '—'}</td>
          <td><span class="badge ${off === 0 ? 'badge-success' : 'badge-destructive'}">${off}</span></td>
          <td>${kept ? '<span class="badge badge-success">Kept</span>' : '<span class="badge badge-warning">Undone</span>'}</td>
        </tr>
      `;
    }).join('');
  }

  function renderPersonaComparison() {
    const container = el('persona-comparison');
    if (!container || !state.comparisons.length) return;

    // Aggregate across all comparison days
    const firstPlays = { sports_fan: [], entertainment_fan: [], current_affairs_fan: [] };
    const learnedPlays = { sports_fan: [], entertainment_fan: [], current_affairs_fan: [] };

    state.comparisons.forEach(c => {
      (c.first || []).forEach(s => {
        PERSONAS.forEach(p => firstPlays[p.key].push(s[p.key]));
      });
      (c.learned || []).forEach(s => {
        PERSONAS.forEach(p => learnedPlays[p.key].push(s[p.key]));
      });
    });

    container.innerHTML = PERSONAS.map(p => {
      const first = firstPlays[p.key];
      const learned = learnedPlays[p.key];
      const firstAvg = first.reduce((a, b) => a + b, 0) / first.length;
      const learnedAvg = learned.reduce((a, b) => a + b, 0) / learned.length;
      const firstOnTarget = first.filter(v => v >= 5 && v <= 6).length;
      const learnedOnTarget = learned.filter(v => v >= 5 && v <= 6).length;

      return `
        <div class="card">
          <div class="card-content">
            <div class="flex justify-between items-center mb-3">
              <h4 class="font-semibold">${p.label}</h4>
              <span class="persona-badge persona-${p.key.replace('_fan', '')}">${p.label}</span>
            </div>
            <div class="grid grid-cols-2 gap-4">
              <div class="text-center p-3 rounded-lg" style="background: hsl(var(--secondary))">
                <div class="font-mono text-xl font-bold text-destructive">${firstAvg.toFixed(1)}</div>
                <div class="text-xs text-muted">First Avg</div>
                <div class="text-xs text-muted mt-1">${firstOnTarget}/${first.length} on target</div>
              </div>
              <div class="text-center p-3 rounded-lg" style="background: hsl(var(--primary) / 0.1)">
                <div class="font-mono text-xl font-bold text-primary">${learnedAvg.toFixed(1)}</div>
                <div class="text-xs text-muted">Learned Avg</div>
                <div class="text-xs text-muted mt-1">${learnedOnTarget}/${learned.length} on target</div>
              </div>
            </div>
            <div class="mt-3">
              <div class="flex justify-between text-xs text-muted mb-1">
                <span>First</span><span>Learned</span>
              </div>
              <div class="comparison-bar" style="height: 24px;">
                <div class="comparison-segment comparison-first" style="width: ${(firstOnTarget / first.length * 100).toFixed(1)}%">${firstOnTarget}/${first.length}</div>
                <div class="comparison-segment comparison-learned" style="width: ${(learnedOnTarget / learned.length * 100).toFixed(1)}%">${learnedOnTarget}/${learned.length}</div>
              </div>
            </div>
          </div>
        </div>
      `;
    }).join('');
  }

  function renderTimeline() {
    const container = el('timeline');
    if (!container || !state.rounds.length) return;

    container.innerHTML = state.rounds.map((r, i) => {
      const scores = {};
      r.plays.forEach(p => { scores[p.persona] = p.words_solved; });
      const off = offTarget(r.plays);
      const kept = r.kept !== undefined ? r.kept : (off === 0 || !r.changes?.length);
      const diag = r.diagnosis || '—';

      return `
        <article class="timeline-item">
          <div class="timeline-dot" style="background: ${off === 0 ? '#34d399' : '#f47230'}"></div>
          <div class="timeline-content">
            <div class="timeline-date">Round ${i + 1} · ${formatDate(r.day)}</div>
            <div class="timeline-title">Strategy ${r.strategy_version_before || `v${i}`} → ${r.strategy_version_after || `v${i + 1}`}</div>
            <div class="timeline-meta">
              <span class="timeline-tag">Sports: ${scores.sports_fan ?? '—'}</span>
              <span class="timeline-tag">Ent: ${scores.entertainment_fan ?? '—'}</span>
              <span class="timeline-tag">CA: ${scores.current_affairs_fan ?? '—'}</span>
              <span class="timeline-tag ${off === 0 ? 'badge-success' : 'badge-destructive'}">Off target: ${off}</span>
              <span class="timeline-tag ${kept ? 'badge-success' : 'badge-warning'}">${kept ? 'Kept' : 'Undone'}</span>
            </div>
            ${r.changes?.length ? `<div class="mt-2 text-sm"><strong>Changes:</strong> ${r.changes.join('; ')}</div>` : ''}
            ${diag !== '—' ? `<div class="mt-2 text-sm text-muted"><strong>Diagnosis:</strong> ${diag}</div>` : ''}
          </div>
        </article>
      `;
    }).join('');
  }

  function renderStrategyMix() {
    const container = el('strategy-mix');
    if (!container || !state.rounds.length) return;

    // Initial strategy
    const initial = state.learningMemory?.current_strategy || state.strategy;
    if (!initial) return;

    const rounds = [initial, ...state.rounds.map(r => ({ mix: r.strategy_version_after }))].filter(Boolean);

    container.innerHTML = rounds.map((s, i) => {
      const mix = s.mix || {};
      const labels = [
        { key: 'sports_headline', label: 'Sports H', class: 'strategy-h' },
        { key: 'sports_article', label: 'Sports A', class: 'strategy-a' },
        { key: 'entertainment_headline', label: 'Ent H', class: 'strategy-eh' },
        { key: 'entertainment_article', label: 'Ent A', class: 'strategy-ea' },
        { key: 'current_affairs_headline', label: 'CA H', class: 'strategy-ch' },
        { key: 'current_affairs_article', label: 'CA A', class: 'strategy-ca' },
      ];

      const total = labels.reduce((sum, l) => sum + (mix[l.key] || 0), 0);

      return `
        <div>
          <div class="flex justify-between text-sm mb-2">
            <span class="font-medium">${i === 0 ? 'Initial (v0)' : `After Round ${i} (${s.version || `v${i}`})`}</span>
            <span class="text-muted">${total} words total</span>
          </div>
          <div class="strategy-bar" role="img" aria-label="${labels.map(l => `${l.label}: ${mix[l.key] || 0}`).join(', ')}">
            ${labels.map(l => `<div class="strategy-segment ${l.class}" title="${l.label}: ${mix[l.key] || 0}">${mix[l.key] || 0}</div>`).join('')}
          </div>
        </div>
      `;
    }).join('');
  }

  function renderStrategyRules() {
    const container = el('strategy-rules');
    if (!container) return;

    const rules = state.learningMemory?.current_strategy?.rules || state.strategy?.rules || [];

    if (!rules.length) {
      container.innerHTML = '<p class="text-muted text-center py-8">No rules learned yet.</p>';
      return;
    }

    container.innerHTML = rules.map((rule, i) => `
      <div class="card">
        <div class="card-content">
          <div class="flex gap-3">
            <span class="badge badge-info font-mono">Rule ${i + 1}</span>
            <p class="text-sm flex-1">${rule.text || rule}</p>
          </div>
          ${rule.results?.length ? `
            <div class="mt-2 flex gap-2 flex-wrap" aria-label="Round results">
              ${rule.results.map((r, ri) => `
                <span class="badge ${r === 0 ? 'badge-success' : (r <= 2 ? 'badge-warning' : 'badge-destructive')} font-mono text-xs">
                  R${ri + 1}: ${r}
                </span>
              `).join('')}
            </div>
          ` : ''}
        </div>
      </div>
    `).join('');
  }

  function renderPuzzles() {
    const container = el('puzzles-grid');
    if (!container || !state.finalPuzzles.length) return;

    container.innerHTML = state.finalPuzzles.map((puzzle, i) => {
      const baseline = state.baselinePuzzles[i];
      const learnedOff = offTarget(puzzle.plays);
      const baselineOff = baseline ? offTarget(baseline.plays) : null;

      const scores = {};
      puzzle.plays.forEach(p => { scores[p.persona] = p.words_solved; });

      return `
        <article class="card puzzle-card" data-puzzle-index="${i}" tabindex="0" role="button" aria-label="Play puzzle ${i + 1} from ${formatDate(puzzle.news_date)}">
          <div class="card-header">
            <div class="flex justify-between items-start">
              <div>
                <h3 class="font-semibold">Puzzle ${i + 1}</h3>
                <p class="text-sm text-muted">${formatDate(puzzle.news_date)}</p>
              </div>
              <span class="badge ${learnedOff === 0 ? 'badge-success' : 'badge-warning'}">${learnedOff} off target</span>
            </div>
          </div>
          <div class="card-content">
            <div class="grid grid-cols-3 gap-2 text-center mb-4">
              <div class="p-2 rounded" style="background: hsl(var(--brand-blue) / 0.1); border: 1px solid hsl(var(--brand-blue) / 0.3)">
                <div class="font-mono text-xl font-bold text-primary">${scores.sports_fan ?? '—'}</div>
                <div class="text-xs text-muted">Sports</div>
              </div>
              <div class="p-2 rounded" style="background: hsl(var(--brand-amber) / 0.1); border: 1px solid hsl(var(--brand-amber) / 0.3)">
                <div class="font-mono text-xl font-bold text-amber">${scores.entertainment_fan ?? '—'}</div>
                <div class="text-xs text-muted">Entertainment</div>
              </div>
              <div class="p-2 rounded" style="background: hsl(var(--brand-accent) / 0.1); border: 1px solid hsl(var(--brand-accent) / 0.3)">
                <div class="font-mono text-xl font-bold text-primary">${scores.current_affairs_fan ?? '—'}</div>
                <div class="text-xs text-muted">Current Affairs</div>
              </div>
            </div>
            ${baselineOff !== null ? `
              <div class="text-sm text-muted">
                Baseline: <span class="font-mono text-destructive">${baselineOff}</span> off target
                <span class="mx-2">→</span>
                Learned: <span class="font-mono text-primary">${learnedOff}</span> off target
                <span class="font-semibold text-primary ml-2">(${learnedOff - baselineOff >= 0 ? '+' : ''}${learnedOff - baselineOff})</span>
              </div>
            ` : ''}
            <div class="mt-4 flex gap-2">
              <button class="btn btn-primary flex-1" data-action="play" data-index="${i}">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/></svg>
                Play Puzzle
              </button>
              <button class="btn btn-ghost" data-action="view-json" data-index="${i}" aria-label="View puzzle JSON">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><polyline points="10 9 9 9 8 9"/></svg>
              </button>
            </div>
          </div>
        </article>
      `;
    }).join('');

    // Add click handlers
    container.querySelectorAll('[data-action="play"]').forEach(btn => {
      btn.addEventListener('click', e => {
        e.stopPropagation();
        const idx = parseInt(btn.dataset.index);
        openPuzzlePlayer(idx);
      });
    });

    container.querySelectorAll('[data-action="view-json"]').forEach(btn => {
      btn.addEventListener('click', e => {
        e.stopPropagation();
        const idx = parseInt(btn.dataset.index);
        viewPuzzleJSON(idx);
      });
    });

    container.querySelectorAll('.puzzle-card').forEach(card => {
      card.addEventListener('click', () => {
        const idx = parseInt(card.dataset.puzzleIndex);
        openPuzzlePlayer(idx);
      });
      card.addEventListener('keydown', e => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          const idx = parseInt(card.dataset.puzzleIndex);
          openPuzzlePlayer(idx);
        }
      });
    });
  }

  function renderAblation() {
    const tbody = el('ablation-body');
    if (!tbody || !state.ablation) return;

    const summary = state.ablation.summary;
    const conditions = ['first', 'mix_only', 'rules_only', 'learned'];

    tbody.innerHTML = conditions.map(key => {
      const s = summary[key];
      if (!s) return '';
      const labels = {
        first: 'Baseline (v0)',
        mix_only: 'Mix Only',
        rules_only: 'Rules Only',
        learned: 'Full Learned',
      };
      return `
        <tr>
          <td><strong>${labels[key]}</strong></td>
          <td>${key === 'first' ? 'v0 baseline' : (key.includes('mix') ? 'learned' : 'v0 baseline')}</td>
          <td>${key === 'first' ? 'none' : (key.includes('rules') ? 'learned' : 'none')}</td>
          <td class="font-mono">${s.mean_words_solved?.toFixed(2) ?? '—'}</td>
          <td class="font-mono ${key === 'learned' ? 'text-primary' : (key === 'first' ? 'text-destructive' : '')}">${s.mean_off_target_per_puzzle?.toFixed(2) ?? '—'}</td>
          <td class="font-mono">${(s.target_hit_rate * 100).toFixed(0)}%</td>
        </tr>
      `;
    }).join('');
  }

  // ============================================================
  // Puzzle Player Logic
  // ============================================================
  function buildPuzzleGrid(puzzle) {
    const words = puzzle.words;
    const gridSize = 9;
    const grid = Array(gridSize).fill(null).map(() => Array(gridSize).fill(null));

    // Mark black cells
    words.forEach(w => {
      const len = w.answer.length;
      const dr = w.direction === 'down' ? 1 : 0;
      const dc = w.direction === 'across' ? 1 : 0;
      for (let i = 0; i < len; i++) {
        const r = w.row + i * dr;
        const c = w.col + i * dc;
        if (r >= 0 && r < gridSize && c >= 0 && c < gridSize) {
          grid[r][c] = { answer: w.answer[i], wordId: w.id, index: i, direction: w.direction };
        }
      }
    });

    // Determine clue numbers
    const clueNums = {};
    let num = 1;
    for (let r = 0; r < gridSize; r++) {
      for (let c = 0; c < gridSize; c++) {
        if (!grid[r][c]) continue;
        const acrossStart = (c === 0 || !grid[r][c-1]);
        const downStart = (r === 0 || !grid[r-1][c]);
        if (acrossStart || downStart) {
          clueNums[`${r},${c}`] = num++;
        }
      }
    }

    return { grid, clueNums, words: words.reduce((acc, w) => { acc[w.id] = w; return acc; }, {}) };
  }

  function openPuzzlePlayer(index) {
    currentPuzzle = state.finalPuzzles[index];
    const { grid, clueNums, words } = buildPuzzleGrid(currentPuzzle);
    puzzleGrid = grid;
    userAnswers = {};
    selectedCell = null;
    selectedDirection = 'across';

    // Update UI
    el('player-title').textContent = `Play Puzzle ${index + 1}`;
    el('player-subtitle').textContent = `${formatDate(currentPuzzle.news_date)} · ${currentPuzzle.words.length} words · ${currentPuzzle.words.filter(w => w.direction === 'across').length} Across, ${currentPuzzle.words.filter(w => w.direction === 'down').length} Down`;
    document.getElementById('puzzle-player').style.display = 'block';
    document.getElementById('final-evaluation').style.display = 'none';
    document.getElementById('learning-progress').style.display = 'none';

    renderPuzzleGrid(grid, clueNums, words);
    renderClues(words, clueNums);
    renderPuzzleInfo(currentPuzzle, words);

    // Focus first cell
    setTimeout(() => focusFirstCell(), 100);
  }

  function focusFirstCell() {
    for (let r = 0; r < 9; r++) {
      for (let c = 0; c < 9; c++) {
        if (puzzleGrid[r][c]) {
          selectCell(r, c);
          return;
        }
      }
    }
  }

  function renderPuzzleGrid(grid, clueNums, words) {
    const container = el('puzzle-grid-container');
    const svgNS = 'http://www.w3.org/2000/svg';
    const cellSize = 44;
    const gap = 2;
    const gridSize = 9;
    const width = gridSize * (cellSize + gap) - gap;
    const height = gridSize * (cellSize + gap) - gap;

    let svg = `<svg xmlns="${svgNS}" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" role="grid" aria-label="Crossword grid">`;

    for (let r = 0; r < gridSize; r++) {
      for (let c = 0; c < gridSize; c++) {
        const x = c * (cellSize + gap);
        const y = r * (cellSize + gap);
        const cell = grid[r][c];
        const num = clueNums[`${r},${c}`];
        const isSelected = selectedCell && selectedCell.r === r && selectedCell.c === c;
        const userAns = userAnswers[`${r},${c}`]?.toUpperCase() || '';
        const correctAns = cell ? cell.answer : '';
        const isCorrect = userAns && userAns === correctAns;
        const isIncorrect = userAns && userAns !== correctAns;

        if (!cell) {
          svg += `<rect x="${x}" y="${y}" width="${cellSize}" height="${cellSize}" fill="hsl(var(--foreground))" rx="2"/>`;
        } else {
          const fill = isSelected ? 'hsl(var(--primary) / 0.15)' : (isCorrect ? 'hsl(var(--primary) / 0.2)' : (isIncorrect ? 'hsl(var(--destructive) / 0.1)' : 'hsl(var(--background))'));
          const stroke = isSelected ? 'hsl(var(--primary))' : (isCorrect ? 'hsl(var(--primary))' : (isIncorrect ? 'hsl(var(--destructive))' : 'hsl(var(--border))'));
          const strokeWidth = isSelected || isCorrect || isIncorrect ? '2' : '1';

          svg += `<rect x="${x}" y="${y}" width="${cellSize}" height="${cellSize}" fill="${fill}" stroke="${stroke}" stroke-width="${strokeWidth}" rx="3" data-r="${r}" data-c="${c}" tabindex="0" role="gridcell" aria-label="${num ? `${num} Across/Down` : 'Cell'}"/>`

          if (num) {
            svg += `<text x="${x + 4}" y="${y + 12}" font-size="9" font-weight="600" font-family="JetBrains Mono, monospace" fill="hsl(var(--muted-foreground))" pointer-events="none">${num}</text>`;
          }

          if (userAns) {
            svg += `<text x="${x + cellSize/2}" y="${y + cellSize/2 + 5}" font-size="18" font-weight="700" font-family="JetBrains Mono, monospace" fill="${isCorrect ? 'hsl(var(--primary))' : 'hsl(var(--destructive))'}" text-anchor="middle" pointer-events="none">${userAns}</text>`;
          } else if (correctAns && (isSelected || isCorrect || isIncorrect)) {
            // Show answer when revealed
            svg += `<text x="${x + cellSize/2}" y="${y + cellSize/2 + 5}" font-size="18" font-weight="700" font-family="JetBrains Mono, monospace" fill="hsl(var(--muted-foreground))" text-anchor="middle" pointer-events="none" opacity="0.5">${correctAns}</text>`;
          }
        }
      }
    }

    svg += '</svg>';
    container.innerHTML = svg;

    // Add click handlers
    container.querySelectorAll('[data-r]').forEach(rect => {
      rect.addEventListener('click', () => {
        selectCell(parseInt(rect.dataset.r), parseInt(rect.dataset.c));
      });
      rect.addEventListener('keydown', e => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          selectCell(parseInt(rect.dataset.r), parseInt(rect.dataset.c));
        }
      });
    });
  }

  function selectCell(r, c) {
    if (!puzzleGrid[r][c]) return;
    selectedCell = { r, c };
    // Determine direction preference
    const cell = puzzleGrid[r][c];
    const acrossStart = (c === 0 || !puzzleGrid[r][c-1]);
    const downStart = (r === 0 || !puzzleGrid[r-1][c]);
    if (acrossStart && !downStart) selectedDirection = 'across';
    else if (downStart && !acrossStart) selectedDirection = 'down';
    // If both, keep current direction

    renderPuzzleGrid(puzzleGrid, getClueNums(), getWords());
    highlightCluesForCell(r, c);
  }

  function getClueNums() {
    const clueNums = {};
    let num = 1;
    for (let r = 0; r < 9; r++) {
      for (let c = 0; c < 9; c++) {
        if (!puzzleGrid[r][c]) continue;
        const acrossStart = (c === 0 || !puzzleGrid[r][c-1]);
        const downStart = (r === 0 || !puzzleGrid[r-1][c]);
        if (acrossStart || downStart) {
          clueNums[`${r},${c}`] = num++;
        }
      }
    }
    return clueNums;
  }

  function getWords() {
    return currentPuzzle.words.reduce((acc, w) => { acc[w.id] = w; return acc; }, {});
  }

  function highlightCluesForCell(r, c) {
    const clueNums = getClueNums();
    const num = clueNums[`${r},${c}`];
    if (!num) return;

    // Find the clue elements and highlight
    document.querySelectorAll('.clue-item').forEach(item => {
      const label = item.querySelector('.clue-label');
      if (label && label.textContent.includes(String(num))) {
        item.style.borderColor = 'hsl(var(--primary))';
        item.style.boxShadow = 'var(--shadow-sm)';
        item.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      } else {
        item.style.borderColor = '';
        item.style.boxShadow = '';
      }
    });
  }

  function renderClues(wordsMap, clueNums) {
    const acrossContainer = el('across-clues');
    const downContainer = el('down-clues');

    const across = [];
    const down = [];

    currentPuzzle.words.forEach(w => {
      const num = clueNums[`${w.row},${w.col}`];
      if (!num) return;
      const item = { num, id: w.id, clue: w.clue, length: w.answer.length, direction: w.direction, answer: w.answer };
      if (w.direction === 'across') across.push(item);
      else down.push(item);
    });

    across.sort((a, b) => a.num - b.num);
    down.sort((a, b) => a.num - b.num);

    const renderClueList = (items, container) => {
      container.innerHTML = items.map(item => {
        const userAns = getUserAnswerForWord(item.id);
        const isCorrect = userAns && userAns.toUpperCase() === item.answer;
        const isIncorrect = userAns && userAns.toUpperCase() !== item.answer;
        return `
          <div class="clue-item" data-word-id="${item.id}" data-direction="${item.direction}">
            <span class="clue-label">${item.num}${item.direction === 'across' ? 'A' : 'D'}</span>
            <span class="clue-text">${item.clue}</span>
            <span class="font-mono text-xs text-muted">(${item.length})</span>
            <input type="text" class="clue-input ${isCorrect ? 'correct' : ''} ${isIncorrect ? 'incorrect' : ''}" 
                   maxlength="${item.length}" 
                   data-word-id="${item.id}" 
                   data-direction="${item.direction}"
                   value="${userAns || ''}"
                   placeholder="${'□'.repeat(item.length)}"
                   aria-label="${item.num}${item.direction === 'across' ? ' Across' : ' Down'} clue"
                   autocomplete="off" spellcheck="false">
          </div>
        `;
      }).join('');
    };

    renderClueList(across, acrossContainer);
    renderClueList(down, downContainer);

    // Add input handlers
    document.querySelectorAll('.clue-input').forEach(input => {
      input.addEventListener('input', e => {
        e.target.value = e.target.value.toUpperCase().replace(/[^A-Z]/g, '');
        const wordId = e.target.dataset.wordId;
        const direction = e.target.dataset.direction;
        const val = e.target.value;
        if (val) {
          // Fill grid cells
          const word = wordsMap[wordId];
          if (word) {
            const dr = direction === 'down' ? 1 : 0;
            const dc = direction === 'across' ? 1 : 0;
            for (let i = 0; i < val.length && i < word.answer.length; i++) {
              const r = word.row + i * dr;
              const c = word.col + i * dc;
              userAnswers[`${r},${c}`] = val[i];
            }
          }
        }
        renderPuzzleGrid(puzzleGrid, getClueNums(), wordsMap);
        updateClueInputStates(wordsMap);
      });

      input.addEventListener('keydown', e => {
        if (e.key === 'Backspace' && !e.target.value) {
          // Clear the cell and move to previous
          const wordId = e.target.dataset.wordId;
          const direction = e.target.dataset.direction;
          const word = wordsMap[wordId];
          if (word) {
            const dr = direction === 'down' ? 1 : 0;
            const dc = direction === 'across' ? 1 : 0;
            for (let i = 0; i < word.answer.length; i++) {
              const r = word.row + i * dr;
              const c = word.col + i * dc;
              delete userAnswers[`${r},${c}`];
            }
          }
          renderPuzzleGrid(puzzleGrid, getClueNums(), wordsMap);
          updateClueInputStates(wordsMap);
        }
        if (e.key === 'ArrowRight' || e.key === 'ArrowLeft' || e.key === 'ArrowUp' || e.key === 'ArrowDown') {
          navigateGrid(e.key);
        }
        if (e.key === ' ' || e.key === 'Space') {
          e.preventDefault();
          toggleDirection();
        }
      });

      input.addEventListener('focus', () => {
        const wordId = input.dataset.wordId;
        const direction = input.dataset.direction;
        highlightWordInGrid(wordId, direction);
      });
    });
  }

  function getUserAnswerForWord(wordId) {
    const word = currentPuzzle.words.find(w => w.id === wordId);
    if (!word) return '';
    const dr = word.direction === 'down' ? 1 : 0;
    const dc = word.direction === 'across' ? 1 : 0;
    let ans = '';
    for (let i = 0; i < word.answer.length; i++) {
      const r = word.row + i * dr;
      const c = word.col + i * dc;
      ans += userAnswers[`${r},${c}`] || '';
    }
    return ans;
  }

  function updateClueInputStates(wordsMap) {
    document.querySelectorAll('.clue-input').forEach(input => {
      const wordId = input.dataset.wordId;
      const userAns = getUserAnswerForWord(wordId);
      const word = wordsMap[wordId];
      if (!word) return;
      const isComplete = userAns.length === word.answer.length;
      const isCorrect = isComplete && userAns === word.answer;
      const isIncorrect = isComplete && userAns !== word.answer;
      input.classList.toggle('correct', isCorrect);
      input.classList.toggle('incorrect', isIncorrect);
    });
  }

  function highlightWordInGrid(wordId, direction) {
    const word = currentPuzzle.words.find(w => w.id === wordId);
    if (!word) return;
    const dr = direction === 'down' ? 1 : 0;
    const dc = direction === 'across' ? 1 : 0;
    const cells = [];
    for (let i = 0; i < word.answer.length; i++) {
      cells.push({ r: word.row + i * dr, c: word.col + i * dc });
    }
    // Could add visual highlight here
  }

  function navigateGrid(key) {
    if (!selectedCell) return;
    let { r, c } = selectedCell;
    let moved = false;

    switch (key) {
      case 'ArrowUp': r = Math.max(0, r - 1); moved = true; break;
      case 'ArrowDown': r = Math.min(8, r + 1); moved = true; break;
      case 'ArrowLeft': c = Math.max(0, c - 1); moved = true; break;
      case 'ArrowRight': c = Math.min(8, c + 1); moved = true; break;
    }

    if (moved) {
      // Find next valid cell in that direction
      let nr = r, nc = c;
      for (let i = 0; i < 9; i++) {
        if (puzzleGrid[nr][nc]) {
          selectCell(nr, nc);
          break;
        }
        // Continue in same direction
        switch (key) {
          case 'ArrowUp': nr = Math.max(0, nr - 1); break;
          case 'ArrowDown': nr = Math.min(8, nr + 1); break;
          case 'ArrowLeft': nc = Math.max(0, nc - 1); break;
          case 'ArrowRight': nc = Math.min(8, nc + 1); break;
        }
      }
    }
  }

  function toggleDirection() {
    if (!selectedCell) return;
    const { r, c } = selectedCell;
    const acrossStart = (c === 0 || !puzzleGrid[r][c-1]);
    const downStart = (r === 0 || !puzzleGrid[r-1][c]);
    if (acrossStart && downStart) {
      selectedDirection = selectedDirection === 'across' ? 'down' : 'across';
      highlightCluesForCell(r, c);
    }
  }

  function checkPuzzle() {
    const wordsMap = getWords();
    let correct = 0;
    let total = 0;

    currentPuzzle.words.forEach(w => {
      const userAns = getUserAnswerForWord(w.id);
      if (userAns.length === w.answer.length) {
        total++;
        if (userAns === w.answer) correct++;
      }
    });

    const pct = total ? Math.round(correct / total * 100) : 0;
    showToast(`Checked: ${correct}/${total} correct (${pct}%)`, correct === total && total > 0 ? 'success' : 'info');

    // Highlight correct/incorrect
    updateClueInputStates(wordsMap);
    renderPuzzleGrid(puzzleGrid, getClueNums(), wordsMap);
  }

  function revealPuzzle() {
    currentPuzzle.words.forEach(w => {
      const dr = w.direction === 'down' ? 1 : 0;
      const dc = w.direction === 'across' ? 1 : 0;
      for (let i = 0; i < w.answer.length; i++) {
        const r = w.row + i * dr;
        const c = w.col + i * dc;
        userAnswers[`${r},${c}`] = w.answer[i];
      }
    });
    const wordsMap = getWords();
    updateClueInputStates(wordsMap);
    renderPuzzleGrid(puzzleGrid, getClueNums(), wordsMap);
    showToast('All answers revealed', 'info');
  }

  function clearPuzzle() {
    userAnswers = {};
    const wordsMap = getWords();
    updateClueInputStates(wordsMap);
    renderPuzzleGrid(puzzleGrid, getClueNums(), wordsMap);
    showToast('Puzzle cleared', 'info');
  }

  function printPuzzle() {
    window.print();
  }

  function viewPuzzleJSON(index) {
    const puzzle = state.finalPuzzles[index];
    const blob = new Blob([JSON.stringify(puzzle, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `final-${index + 1}.json`;
    a.click();
    URL.revokeObjectURL(url);
    showToast('Downloaded puzzle JSON', 'success');
  }

  function renderPuzzleInfo(puzzle, wordsMap) {
    const container = el('puzzle-info');
    const stats = {};
    puzzle.plays.forEach(p => { stats[p.persona] = p.words_solved; });

    container.innerHTML = `
      <div class="space-3">
        <div>
          <span class="text-xs text-muted">Date</span>
          <div class="font-mono">${formatDate(puzzle.news_date)}</div>
        </div>
        <div>
          <span class="text-xs text-muted">Words</span>
          <div class="font-mono">${puzzle.words.length}</div>
        </div>
        <div>
          <span class="text-xs text-muted">Crossings</span>
          <div class="font-mono">${puzzle.crossings ?? '—'}</div>
        </div>
        <div>
          <span class="text-xs text-muted">Unique Stories</span>
          <div class="font-mono">${puzzle.unique_stories ?? '—'}</div>
        </div>
        <div class="pt-2 border-t">
          <span class="text-xs text-muted">Persona Scores</span>
          <div class="flex gap-4 mt-1 text-sm">
            <span class="persona-badge persona-sports">Sports: ${stats.sports_fan ?? '—'}/8</span>
            <span class="persona-badge persona-entertainment">Ent: ${stats.entertainment_fan ?? '—'}/8</span>
            <span class="persona-badge persona-current">CA: ${stats.current_affairs_fan ?? '—'}/8</span>
          </div>
        </div>
        <div class="pt-2 border-t">
          <span class="text-xs text-muted">Clues</span>
          <div class="mt-2 space-1 text-xs" style="max-height: 200px; overflow-y: auto;">
            ${puzzle.words.map(w => `
              <div class="flex gap-2">
                <span class="font-mono text-primary">${w.id}</span>
                <span class="text-muted flex-1 truncate">${w.clue}</span>
                <span class="font-mono">${w.answer}</span>
              </div>
            `).join('')}
          </div>
        </div>
      </div>
    `;
  }

  function closePuzzlePlayer() {
    document.getElementById('puzzle-player').style.display = 'none';
    document.getElementById('final-evaluation').style.display = 'block';
    document.getElementById('learning-progress').style.display = 'block';
    currentPuzzle = null;
  }

  // ============================================================
  // Tab Handling
  // ============================================================
  function setupTabs() {
    document.querySelectorAll('.tabs').forEach(tabList => {
      const tabs = tabList.querySelectorAll('.tab');
      tabs.forEach(tab => {
        tab.addEventListener('click', () => {
          const panelId = tab.getAttribute('aria-controls');
          const tabListId = tabList.id;

          // Update tabs
          tabList.querySelectorAll('.tab').forEach(t => {
            t.classList.remove('active');
            t.setAttribute('aria-selected', 'false');
          });
          tab.classList.add('active');
          tab.setAttribute('aria-selected', 'true');

          // Update panels
          const panelPrefix = tabListId === 'learning-tabs' ? 'panel-' : 'panel-';
          document.querySelectorAll(`[id^="${panelPrefix}"]`).forEach(panel => {
            panel.classList.remove('active');
          });
          document.getElementById(panelId).classList.add('active');
        });
      });
    });
  }

  // ============================================================
  // Main Initialization
  // ============================================================
  async function init() {
    // Load all data
    const [rounds, comparisons, ablation, finalPuzzles, baselinePuzzles, strategy, learningMemory, runConfig] = await Promise.all([
      loadJSON('round-1.json').then(r => r ? [r] : []),
      // Actually load all rounds
      (async () => {
        const roundFiles = [];
        for (let i = 1; i <= 5; i++) {
          const r = await loadJSON(`round-${i}.json`);
          if (r) roundFiles.push(r);
        }
        return roundFiles;
      })(),
      loadJSON('compare-1.json').then(c => c ? [c] : []),
      (async () => {
        const compFiles = [];
        for (let i = 1; i <= 3; i++) {
          const c = await loadJSON(`compare-${i}.json`);
          if (c) compFiles.push(c);
        }
        return compFiles;
      })(),
      loadJSON('ablation.json'),
      (async () => {
        const puzzles = [];
        for (let i = 1; i <= 3; i++) {
          const p = await loadJSON(`final-${i}.json`);
          if (p) puzzles.push(p);
        }
        return puzzles;
      })(),
      (async () => {
        const puzzles = [];
        for (let i = 1; i <= 3; i++) {
          const p = await loadJSON(`baseline-${i}.json`);
          if (p) puzzles.push(p);
        }
        return puzzles;
      })(),
      loadJSON('strategy.json'),
      loadJSON('learning_memory.json'),
      loadJSON('run_config.json'),
    ]);

    state = { rounds, comparisons, ablation, finalPuzzles, baselinePuzzles, strategy, learningMemory, runConfig };

    // Render everything
    renderCharts();
    renderRoundsTable();
    renderPersonaComparison();
    renderTimeline();
    renderStrategyMix();
    renderStrategyRules();
    renderPuzzles();
    renderAblation();

    // Setup UI
    setupTabs();
    setupEventListeners();

    // Initialize Hairline figure
    initHairlineFigure();
  }

  function renderCharts() {
    // Solved chart
    const solvedSvg = renderSolvedChart(state.rounds);
    const solvedContainer = el('chart-solved');
    if (solvedContainer) {
      solvedContainer.innerHTML = '';
      solvedContainer.appendChild(solvedSvg);
    }

    // Off-target chart
    const offTargetSvg = renderOffTargetChart(state.rounds);
    const offTargetContainer = el('chart-off-target');
    if (offTargetContainer) {
      offTargetContainer.innerHTML = '';
      offTargetContainer.appendChild(offTargetSvg);
    }

    // Comparison chart
    const comparisonSvg = renderComparisonChart(state.comparisons);
    const comparisonContainer = el('chart-comparison');
    if (comparisonContainer) {
      comparisonContainer.innerHTML = '';
      comparisonContainer.appendChild(comparisonSvg);
    }
  }

  function setupEventListeners() {
    // Puzzle player buttons
    el('btn-back-to-puzzles')?.addEventListener('click', closePuzzlePlayer);
    el('btn-check-puzzle')?.addEventListener('click', checkPuzzle);
    el('btn-reveal-puzzle')?.addEventListener('click', revealPuzzle);
    el('btn-clear-puzzle')?.addEventListener('click', clearPuzzle);
    el('btn-print-puzzle')?.addEventListener('click', printPuzzle);

    // Hero buttons (would need backend to actually run)
    el('btn-run-learn')?.addEventListener('click', () => showToast('Run `python run.py learn` in terminal', 'info'));
    el('btn-run-final')?.addEventListener('click', () => showToast('Run `python run.py final` in terminal', 'info'));
    el('btn-view-puzzles')?.addEventListener('click', () => {
      const puzzlesTab = document.querySelector('#tab-puzzles');
      if (puzzlesTab) puzzlesTab.click();
      el('panel-puzzles')?.scrollIntoView({ behavior: 'smooth' });
    });

    // Keyboard shortcuts for puzzle player
    document.addEventListener('keydown', e => {
      if (currentPuzzle && !e.target.matches('input, textarea')) {
        if (e.key === 'Escape') closePuzzlePlayer();
      }
    });
  }

  // ============================================================
  // Hairline Figure Initialization
  // ============================================================
  function initHairlineFigure() {
    // The hairline figure is auto-initialized by the hairline kernel
    // when the crossword-figure.js loads. We just need to ensure
    // the canvas is ready.
    const canvas = document.getElementById('hairline-crossword');
    if (canvas && window.hairline) {
      // Hairline will mount automatically
      console.log('Hairline figure ready');
    }
  }

  // Start
  document.addEventListener('DOMContentLoaded', init);
})();