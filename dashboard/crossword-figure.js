/** NewsGrid: isometric sfinal-6 tray; hover lifts run, press flips crossing, lenses lift persona solves. */
const { Cam, clamp, disposer, facing, fit, flatDot, mk, place, pointer, prism, proj, put, register, rings, seg, solid, tdone, tset, tval, tween, unproj } = HL;

const GRID = [
  "CUSTOMARY", "###R#####", "S#NIEMANN", "H##N#####", "ARRAKIS#M",
  "R##M####Y", "MOTORISTS", "A##O####A", "###L#MAHA",
];
const WORDS = [
  { id: "1A", dir: "a", r: 0, c: 0, len: 9 }, { id: "2D", dir: "d", r: 0, c: 3, len: 9 },
  { id: "3D", dir: "d", r: 2, c: 0, len: 6 }, { id: "4A", dir: "a", r: 2, c: 2, len: 7 },
  { id: "5A", dir: "a", r: 4, c: 0, len: 7 }, { id: "6D", dir: "d", r: 4, c: 8, len: 5 },
  { id: "7A", dir: "a", r: 6, c: 0, len: 9 }, { id: "8A", dir: "a", r: 8, c: 5, len: 4 },
];
const PERSONA_SOLVES = {
  sports_fan: ["2D", "3D", "4A", "5A", "6D", "7A"],
  entertainment_fan: ["2D", "3D", "4A", "5A", "6D", "7A"],
  current_affairs_fan: ["3D", "4A", "5A"],
};
const PERSONA_NAMES = {
  sports_fan: "sports 6 / 8 solved",
  entertainment_fan: "entertainment 6 / 8 solved",
  current_affairs_fan: "current affairs 3 / 8 solved",
};

const N = 9, CELL = 16, GAP = 1.6, PAD = 8, BASE_H = 7, T1 = N * CELL, X0 = -PAD, X1 = T1 + PAD;
const REST_FOCUS = "2D";

const WORD_OF = new Map();
for (const w of WORDS) {
  for (let i = 0; i < w.len; i++) {
    const k = `${w.r + (w.dir === "d" ? i : 0)},${w.c + (w.dir === "a" ? i : 0)}`;
    if (!WORD_OF.has(k)) WORD_OF.set(k, []);
    WORD_OF.get(k).push({ w, i });
  }
}

function mount({ stage, svg, read }, value) {
  const bag = disposer();
  let liftMax = value;
  const C = Cam(45, 0.5, 1.48);
  fit(C, [[X0, X0, -BASE_H], [X1, X1, -BASE_H], [X1, X0, 0], [X0, X1, 0], [X0, X0, 20], [X1, X1, 14]], 200, 166);
  const P = proj(C), front = facing(C);

  const g = mk("g", {}, svg);
  const trayRings = rings(X0, X0, X1, X1, 7, 1.8);
  put(solid(g), prism(P, front, trayRings[0], trayRings[1], -BASE_H, 0));

  const guide = mk("path", { class: "nf dash lo" }, g);
  let gd = "";
  for (let k = 0; k <= N; k += 3) {
    gd += seg(P(k * CELL, 0, 0.05), P(k * CELL, T1, 0.05)) + seg(P(0, k * CELL, 0.05), P(T1, k * CELL, 0.05));
  }
  guide.setAttribute("d", gd);

  const tiles = [];
  for (let r = 0; r < N; r++) {
    for (let c = 0; c < N; c++) {
      if (GRID[r][c] === "#") continue;
      const x0 = c * CELL + GAP * 0.5, y0 = r * CELL + GAP * 0.5;
      const x1 = (c + 1) * CELL - GAP * 0.5, y1 = (r + 1) * CELL - GAP * 0.5;
      const [ring, inner] = rings(x0, y0, x1, y1, 2.2, 1.1);
      const members = WORD_OF.get(`${r},${c}`) || [];
      const cross = members.length > 1;
      const restZ = 2.6 + (cross ? 2.4 : 0) + Math.sin(r * 0.6 + c * 0.45) * 1.1;
      tiles.push({ r, c, x0, y0, x1, y1, ring, inner, members, cross, restZ, z: tween(restZ), lastZ: -1 });
    }
  }
  tiles.sort((a, b) => (a.r + a.c) - (b.r + b.c));
  for (const t of tiles) {
    t.el = solid(g);
    t.dot = t.cross ? flatDot(t.el.g, C, 1.35, "dot m") : null;
  }

  function pickTile([sx, sy]) {
    const [wx, wy] = unproj(C, sx, sy, 2.5);
    const c = Math.floor(wx / CELL), r = Math.floor(wy / CELL);
    if (r < 0 || r >= N || c < 0 || c >= N || GRID[r][c] === "#") return null;
    return tiles.find((t) => t.r === r && t.c === c) || null;
  }

  function paintTile(t, zNow) {
    put(t.el, prism(P, front, t.ring, t.inner, 0, zNow));
    if (t.dot) place(t.dot, P((t.x0 + t.x1) / 2, (t.y0 + t.y1) / 2, zNow));
  }

  const restAnchor = tiles.find((t) => t.members.some((m) => m.w.id === REST_FOCUS)) || tiles[0];
  let activeWord = REST_FOCUS, activeAnchor = restAnchor, activeLens = "rest", toggleIdx = 0;

  function activeSet() {
    if (activeLens !== "rest" && PERSONA_SOLVES[activeLens]) {
      return new Set(PERSONA_SOLVES[activeLens]);
    }
    return activeWord ? new Set([activeWord]) : new Set();
  }

  function applyHighlight() {
    const hi = activeSet();
    for (const t of tiles) {
      const hit = t.members.some((m) => hi.has(m.w.id));
      t.el.sil.classList.toggle("hi", hit);
      if (t.dot) t.dot.classList.toggle("m", !hit);
    }
  }

  const B = register(stage, (_dt, now) => {
    let moving = false;
    for (const t of tiles) {
      const zNow = tval(t.z, now);
      if (zNow !== t.lastZ) { t.lastZ = zNow; paintTile(t, zNow); }
      if (!tdone(t.z, now)) moving = true;
    }
    return moving;
  });
  bag.add(B.unregister);

  function selectWord(wordId, anchorTile, now) {
    const exitedLens = activeLens !== "rest";
    activeLens = "rest";
    activeWord = wordId;
    activeAnchor = anchorTile;
    if (exitedLens) {
      stage.dispatchEvent(new CustomEvent("newsgrid:lens-reset"));
    }
    for (const t of tiles) {
      const onWord = !!wordId && t.members.some((m) => m.w.id === wordId);
      const dist = anchorTile ? Math.abs(t.r - anchorTile.r) + Math.abs(t.c - anchorTile.c) : 0;
      tset(t.z, onWord ? t.restZ + liftMax : t.restZ, now, dist * 38);
    }
    applyHighlight();
    const w = wordId ? WORDS.find((x) => x.id === wordId) : null;
    read.textContent = w ? `${w.id}, ${w.len} letters` : "rest";
    B.wake();
  }

  function setPersonaLens(lens) {
    const now = performance.now();
    if (!lens || lens === "rest" || !PERSONA_SOLVES[lens]) {
      selectWord(REST_FOCUS, restAnchor, now);
      read.textContent = "rest";
      return;
    }
    activeLens = lens;
    activeWord = null;
    const solved = new Set(PERSONA_SOLVES[lens]);
    for (const t of tiles) {
      const hit = t.members.some((m) => solved.has(m.w.id));
      const dist = t.r + t.c;
      tset(t.z, hit ? t.restZ + liftMax * 0.85 : t.restZ * 0.72, now, dist * 24);
    }
    applyHighlight();
    read.textContent = PERSONA_NAMES[lens] || lens;
    B.wake();
  }

  function onMove(pt) {
    if (activeLens !== "rest") return;
    const t = pickTile(pt);
    if (!t) { if (activeWord !== null) selectWord(null, null, performance.now()); return; }
    const chosen = t.members[toggleIdx % t.members.length].w.id;
    if (chosen !== activeWord || t !== activeAnchor) selectWord(chosen, t, performance.now());
  }

  function onDown(pt) {
    const t = pickTile(pt);
    if (!t) return;
    if (t.members.length > 1) toggleIdx++;
    selectWord(t.members[toggleIdx % t.members.length].w.id, t, performance.now());
  }

  function onLeave() {
    if (activeLens !== "rest") return;
    toggleIdx = 0;
    selectWord(REST_FOCUS, restAnchor, performance.now());
  }

  applyHighlight();
  read.textContent = "rest";
  for (const t of tiles) { t.lastZ = t.restZ; paintTile(t, t.restZ); }

  bag.add(pointer(stage, { move: onMove, down: onDown, leave: onLeave }));
  bag.add(() => svg.replaceChildren());
  return {
    set(v) { liftMax = clamp(v, 2, 16); if (activeLens !== "rest") setPersonaLens(activeLens); else if (activeWord) selectWord(activeWord, activeAnchor, performance.now()); },
    setPersonaLens,
    destroy: bag.dispose,
  };
}

hairline({
  name: "newsgrid",
  means: "Isometric 9×9 grid of sfinal-6 (2027-01-01): hover lifts the clue run, press toggles crossings, lenses show persona solves.",
  rules: [1, 2, 4, 5, 9, 10],
  range: [4, 9, 14],
  tour: [[267, 138], [200, 175], [167, 213], null],
  mount,
});
