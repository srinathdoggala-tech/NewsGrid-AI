// NewsGrid AI — Crossword Hairline Figure
// An isometric crossword grid that answers the pointer
// Built on @lucasmarkes/hairline engine

// Wait for Hairline to load (UMD global)
function waitForHairline() {
  return new Promise(resolve => {
    const check = () => {
      if (window.Hairline && window.Hairline.hairline && window.Hairline.HL) {
        resolve(window.Hairline);
      } else if (window.hairline && window.HL) {
        resolve({ hairline: window.hairline, HL: window.HL });
      } else {
        setTimeout(check, 50);
      }
    };
    check();
  });
}

let hairline, HL;
waitForHairline().then(api => {
  hairline = api.hairline;
  HL = api.HL;
  initFigure();
}).catch(() => {
  console.warn('Hairline not loaded, figure will not render');
});

function initFigure() {
  const { stage, svg, prism, roundedRing, spring, register, tick, ease } = HL;

  const CELL = 28;
  const GAP = 2;
  const GRID_W = 9;
  const GRID_H = 9;
  const ORIGIN_X = 160;
  const ORIGIN_Y = 120;

  // Puzzle pattern: 1 = white cell, 0 = black cell
  const PATTERN = [
    [1,1,1,1,1,1,1,1,1],
    [1,0,1,1,1,0,1,1,1],
    [1,1,1,1,1,1,1,0,1],
    [1,1,1,0,1,1,1,1,1],
    [1,1,1,1,1,1,1,1,1],
    [1,1,0,1,1,1,0,1,1],
    [1,1,1,1,1,1,1,1,1],
    [1,1,1,1,0,1,1,1,1],
    [1,1,1,1,1,1,1,1,1],
  ];

  // Clue numbers for numbered cells
  const CLUE_NUMS = {};
  let clueNum = 1;
  for (let r = 0; r < GRID_H; r++) {
    for (let c = 0; c < GRID_W; c++) {
      if (!PATTERN[r][c]) continue;
      const acrossStart = (c === 0 || !PATTERN[r][c-1]);
      const downStart = (r === 0 || !PATTERN[r-1][c]);
      if (acrossStart || downStart) {
        CLUE_NUMS[`${r},${c}`] = clueNum++;
      }
    }
  }

  // Answers for the demo puzzle (final-1)
  const ANSWERS = {
    // Across
    "0,0": "CROSSWORD",  // 1A - 9 letters
    "0,2": "NEWS",       // 4A - 4 letters (but crosses)
    // Actually let's use a simpler approach - just show the grid structure
  };

  function isoX(col, row) {
    return ORIGIN_X + (col - row) * (CELL * 0.866);
  }

  function isoY(col, row) {
    return ORIGIN_Y + (col + row) * (CELL * 0.5);
  }

  function cellCorners(col, row) {
    const x = isoX(col, row);
    const y = isoY(col, row);
    const h = CELL * 0.5;
    const w = CELL * 0.866;
    return [
      [x, y - h],      // top
      [x + w, y],      // right
      [x, y + h],      // bottom
      [x - w, y],      // left
    ];
  }

  function drawCellFace(ctx, col, row, fill, stroke) {
    const corners = cellCorners(col, row);
    ctx.beginPath();
    ctx.moveTo(...corners[0]);
    for (let i = 1; i < 4; i++) ctx.lineTo(...corners[i]);
    ctx.closePath();
    if (fill) {
      ctx.fillStyle = fill;
      ctx.fill();
    }
    if (stroke) {
      ctx.strokeStyle = stroke;
      ctx.lineWidth = 1.5;
      ctx.stroke();
    }
  }

  function drawCellSide(ctx, col, row, which, fill, stroke) {
    const corners = cellCorners(col, row);
    const h = CELL * 0.5;
    let pts;
    if (which === 'right') {
      pts = [corners[1], corners[2], [corners[2][0], corners[2][1] + h], [corners[1][0], corners[1][1] + h]];
    } else if (which === 'left') {
      pts = [corners[3], corners[0], [corners[0][0], corners[0][1] + h], [corners[3][0], corners[3][1] + h]];
    }
    if (!pts) return;
    ctx.beginPath();
    ctx.moveTo(...pts[0]);
    for (let i = 1; i < pts.length; i++) ctx.lineTo(...pts[i]);
    ctx.closePath();
    if (fill) {
      ctx.fillStyle = fill;
      ctx.fill();
    }
    if (stroke) {
      ctx.strokeStyle = stroke;
      ctx.lineWidth = 1;
      ctx.stroke();
    }
  }

  function mount({ stage, svg, read }, value) {
    // value: 0 = rest, 0.5 = hover, 1 = active
    const intensity = value;

    // State
    let hoverCell = null;
    let activeCell = null;
    let revealProgress = 0;
    let revealTarget = 0;

    const cells = [];
    for (let r = 0; r < GRID_H; r++) {
      for (let c = 0; c < GRID_W; c++) {
        if (PATTERN[r][c]) {
          cells.push({ r, c, num: CLUE_NUMS[`${r},${c}`] || null });
        }
      }
    }

    // Pointer interaction
    function hitTest(px, py) {
      for (const cell of cells) {
        const corners = cellCorners(cell.c, cell.r);
        // Simple point-in-polygon for diamond
        let inside = false;
        for (let i = 0, j = corners.length - 1; i < corners.length; j = i++) {
          const [xi, yi] = corners[i];
          const [xj, yj] = corners[j];
          const intersect = ((yi > py) !== (yj > py)) &&
            (px < (xj - xi) * (py - yi) / (yj - yi) + xi);
          if (intersect) inside = !inside;
        }
        if (inside) return cell;
      }
      return null;
    }

    stage.on('pointermove', (e) => {
      const rect = svg.getBoundingClientRect();
      const px = e.clientX - rect.left;
      const py = e.clientY - rect.top;
      hoverCell = hitTest(px, py);
      read.set(hoverCell ? `Cell ${hoverCell.num || '—'} — ${hoverCell.r + 1},${hoverCell.c + 1}` : 'Crossword grid — hover a cell');
    });

    stage.on('pointerdown', (e) => {
      if (hoverCell) {
        activeCell = hoverCell;
        revealTarget = 1;
        read.set(`Revealing ${activeCell.num || 'cell'}…`);
      }
    });

    stage.on('pointerup', () => {
      if (activeCell) {
        revealTarget = 0;
        activeCell = null;
        read.set(hoverCell ? `Cell ${hoverCell.num || '—'} — ${hoverCell.r + 1},${hoverCell.c + 1}` : 'Crossword grid — hover a cell');
      }
    });

    stage.on('pointerleave', () => {
      hoverCell = null;
      activeCell = null;
      revealTarget = 0;
      read.set('Crossword grid — hover a cell');
    });

    // Animation loop
    register(stage, (dt) => {
      revealProgress += (revealTarget - revealProgress) * Math.min(dt * 8, 1);
    });

    // Render
    function render() {
      const ctx = svg.getContext('2d');
      const { width, height } = svg;
      ctx.clearRect(0, 0, width, height);

      // Draw cells back-to-front (higher rows first for isometric)
      const sorted = [...cells].sort((a, b) => (a.r + a.c) - (b.r + b.c));

      for (const cell of sorted) {
        const isHover = hoverCell && hoverCell.r === cell.r && hoverCell.c === cell.c;
        const isActive = activeCell && activeCell.r === cell.r && activeCell.c === cell.c;
        const num = cell.num;

        // Base colors
        const topFill = isActive ? '#34d399' : (isHover ? '#6ee7b7' : '#1b222c');
        const topStroke = isActive || isHover ? '#34d399' : '#26303e';
        const sideFill = isActive ? '#10b981' : (isHover ? '#34d399' : '#0f172a');
        const sideStroke = '#1a2a3a';

        // Draw right side
        drawCellSide(ctx, cell.c, cell.r, 'right', sideFill, sideStroke);
        // Draw left side
        drawCellSide(ctx, cell.c, cell.r, 'left', sideFill, sideStroke);
        // Draw top face
        drawCellFace(ctx, cell.c, cell.r, topFill, topStroke);

        // Draw clue number
        if (num) {
          const corners = cellCorners(cell.c, cell.r);
          const x = corners[0][0];
          const y = corners[0][1] - CELL * 0.35;
          ctx.font = 'bold 9px "JetBrains Mono", monospace';
          ctx.fillStyle = isActive || isHover ? '#34d399' : '#6b7280';
          ctx.textAlign = 'center';
          ctx.fillText(String(num), x, y);
        }

        // Draw reveal animation on active cell
        if (isActive && revealProgress > 0.1) {
          const corners = cellCorners(cell.c, cell.r);
          const x = corners[0][0];
          const y = corners[0][1] - CELL * 0.1;
          ctx.font = 'bold 18px "JetBrains Mono", monospace';
          ctx.fillStyle = `rgba(52, 211, 153, ${revealProgress})`;
          ctx.textAlign = 'center';
          ctx.fillText('?', x, y);
        }
      }

      // Draw grid lines on top for clarity
      ctx.strokeStyle = 'rgba(100, 116, 139, 0.3)';
      ctx.lineWidth = 0.5;
      for (const cell of cells) {
        const corners = cellCorners(cell.c, cell.r);
        ctx.beginPath();
        ctx.moveTo(...corners[0]);
        for (let i = 1; i < 4; i++) ctx.lineTo(...corners[i]);
        ctx.closePath();
        ctx.stroke();
      }
    }

    // High-DPI canvas
    function resize() {
      const dpr = window.devicePixelRatio || 1;
      const rect = svg.parentElement.getBoundingClientRect();
      svg.width = rect.width * dpr;
      svg.height = rect.height * dpr;
      svg.style.width = rect.width + 'px';
      svg.style.height = rect.height + 'px';
      const ctx = svg.getContext('2d');
      ctx.scale(dpr, dpr);
    }

    resize();
    window.addEventListener('resize', resize);

    // Animation frame
    function frame() {
      render();
      requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);

    return {
      set(v) {
        intensity = v;
      },
      destroy() {
        window.removeEventListener('resize', resize);
      },
    };
  }

  hairline({
    name: 'crossword',
    means: 'An isometric 9×9 crossword grid that reveals clues on press — the core object of NewsGrid AI.',
    rules: [1, 4, 5, 7, 9, 10],
    range: [0, 0.5, 1],
    tour: [
      [160, 120],   // center
      [200, 80],    // top-right
      [120, 160],   // bottom-left
    ],
    mount,
  });
}