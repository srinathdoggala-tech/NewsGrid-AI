"""Generate a clean one-page REPORT.pdf with an embedded vector 9x9 crossword grid and calibration chart
directly from REPORT.md + deliverables/final-3.json + results/surrogate_eval.json (pure Python stdlib PDF 1.4).

Run:
    python build_pdf.py
"""
import json
import re
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _esc_pdf(text):
    repl = {
        "\u2014": "--", "\u2013": "-", "\u2212": "-", "\u2192": "->", "\u00d7": "x",
        "\u2264": "<=", "\u2265": ">=", "\u2208": "in", "\u2248": "~", "\u2018": "'", "\u2019": "'",
        "\u201c": '"', "\u201d": '"', "\u00b7": "|",
    }
    for k, v in repl.items():
        text = text.replace(k, v)
    text = text.encode("latin-1", "replace").decode("latin-1")
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _strip_md(line):
    line = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line)
    line = line.replace("**", "").replace("`", "")
    line = re.sub(r"\*([^*]+)\*", r"\1", line)
    return line


def _draw_crossword_grid(puzzle, x0, y0, cell=11.0):
    """Draw a crisp vector 9x9 crossword grid with clue numbers and letters."""
    ops = []
    grid = puzzle["grid"]
    starts = {}
    for w in puzzle["words"]:
        num = re.match(r"(\d+)", w["id"]).group(1)
        starts[(w["row"] - 1, w["col"] - 1)] = num
    ops.append("0.6 w 0.25 0.22 0.20 RG")
    for r in range(9):
        for c in range(9):
            cx = x0 + c * cell
            cy = y0 + (8 - r) * cell
            ch = grid[r][c]
            if ch == "#":
                ops.append(f"0.11 0.10 0.09 rg {cx:.1f} {cy:.1f} {cell:.1f} {cell:.1f} re f")
            else:
                ops.append(f"0.99 0.98 0.95 rg {cx:.1f} {cy:.1f} {cell:.1f} {cell:.1f} re B")
                num = starts.get((r, c))
                if num:
                    ops.append(f"BT /F1 3.3 Tf 0.42 0.36 0.30 rg 1 0 0 1 {cx + 1.1:.1f} {cy + cell - 3.6:.1f} Tm ({num}) Tj ET")
                ops.append(f"BT /F2 6.0 Tf 0.11 0.10 0.09 rg 1 0 0 1 {cx + cell * 0.31:.1f} {cy + cell * 0.26:.1f} Tm ({_esc_pdf(ch)}) Tj ET")
    ops.append(f"BT /F2 6.5 Tf 0.11 0.10 0.09 rg 1 0 0 1 {x0:.1f} {y0 + 9 * cell + 4:.1f} Tm ({_esc_pdf(puzzle['puzzle_id'] + ' · ' + puzzle['news_date'])}) Tj ET")
    scores_str = " / ".join(str(p["words_solved"]) for p in puzzle["plays"])
    ops.append(f"BT /F1 5.6 Tf 0.35 0.30 0.26 rg 1 0 0 1 {x0:.1f} {y0 - 7.5:.1f} Tm ({_esc_pdf('Scores: ' + scores_str + ' of 8')}) Tj ET")
    return ops


def _draw_calibration_bars(ev, x0, y0, width=155.0, height=74.0):
    """Draw a vector bar chart comparing off-target error across baseline, optional word-only, and full surrogate."""
    ops = [
        f"BT /F2 6.8 Tf 0.11 0.10 0.09 rg 1 0 0 1 {x0:.1f} {y0 + height + 10:.1f} Tm (Mean off-target per puzzle \\(lower is better\\)) Tj ET",
        f"0.4 w 0.72 0.68 0.62 RG {x0:.1f} {y0:.1f} m {x0 + width:.1f} {y0:.1f} l S",
    ]
    arms = [("Baseline", ev["comparison"]["first"]["mean_off_target_per_puzzle"], (0.62, 0.56, 0.50))]
    if ev.get("ablation_3arm"):
        arms.append(("Words only", ev["ablation_3arm"]["sword"]["mean_off_target"], (0.14, 0.44, 0.34)))
        arms.append(("Tiers 1-3", ev["comparison"]["learned"]["mean_off_target_per_puzzle"], (0.76, 0.52, 0.24)))
    else:
        arms.append(("Surrogate", ev["comparison"]["learned"]["mean_off_target_per_puzzle"], (0.14, 0.44, 0.34)))
    max_v = max(2.5, max(v for _, v, _ in arms) * 1.18)
    slot = width / len(arms)
    bw = min(34.0, slot * 0.55)
    for i, (label, val, (cr, cg, cb)) in enumerate(arms):
        bx = x0 + i * slot + (slot - bw) / 2
        bh = max(1.5, (val / max_v) * (height - 14))
        ops.append(f"{cr:.2f} {cg:.2f} {cb:.2f} rg {bx:.1f} {y0 + 0.5:.1f} {bw:.1f} {bh:.1f} re f")
        ops.append(f"BT /F2 6.8 Tf 0.11 0.10 0.09 rg 1 0 0 1 {bx + bw / 2 - 7:.1f} {y0 + bh + 3:.1f} Tm ({val:.2f}) Tj ET")
        ops.append(f"BT /F1 5.8 Tf 0.25 0.22 0.20 rg 1 0 0 1 {bx + bw / 2 - len(label) * 1.45:.1f} {y0 - 8:.1f} Tm ({_esc_pdf(label)}) Tj ET")
    bss = ev.get("brier_skill_vs_base_rate")
    if bss is not None:
        note = f"Brier {ev['mean_brier_surrogate']:.3f} vs base-rate {ev['mean_brier_base_rate_sfinal']:.3f} (BSS {bss:+.1%})"
        ops.append(f"BT /F1 5.4 Tf 0.35 0.30 0.26 rg 1 0 0 1 {x0:.1f} {y0 - 17:.1f} Tm ({_esc_pdf(note)}) Tj ET")
    return ops


def render_pdf(md_text, out_path):
    lines = []
    for raw in md_text.splitlines():
        s = raw.strip()
        if not s or set(s) <= {"-", "|", ":", " "}:
            if s == "":
                lines.append(("gap", ""))
            continue
        if s.startswith("# "):
            lines.append(("h1", _strip_md(s[2:])))
        elif s.startswith("## "):
            lines.append(("h2", _strip_md(s[3:])))
        elif s.startswith("|"):
            cols = [c.strip() for c in s.strip("|").split("|")]
            lines.append(("row", " | ".join(_strip_md(c) for c in cols)))
        elif s.startswith("- "):
            for i, chunk in enumerate(textwrap.wrap(_strip_md(s[2:]), width=124)):
                lines.append(("body", ("- " if i == 0 else "  ") + chunk))
        else:
            for chunk in textwrap.wrap(_strip_md(s), width=126):
                lines.append(("body", chunk))

    y = 758
    ops = [
        # Subtle warm editorial header accent bar
        "0.14 0.44 0.34 rg 36 774 540 3 re f",
        "BT",
        "0.11 0.10 0.09 rg",
    ]
    for kind, txt in lines:
        if y < 142:
            break
        if kind == "gap":
            y -= 4
            continue
        if kind == "h1":
            ops.append(f"/F2 13 Tf 1 0 0 1 36 {y} Tm ({_esc_pdf(txt)}) Tj")
            y -= 17
        elif kind == "h2":
            y -= 3
            ops.append(f"/F2 9.2 Tf 1 0 0 1 36 {y} Tm ({_esc_pdf(txt)}) Tj")
            y -= 12
        elif kind == "row":
            ops.append(f"/F3 5.8 Tf 1 0 0 1 38 {y} Tm ({_esc_pdf(txt)}) Tj")
            y -= 9.5
        else:
            ops.append(f"/F1 7.7 Tf 1 0 0 1 36 {y} Tm ({_esc_pdf(txt)}) Tj")
            y -= 10.2
    ops.append("ET")

    # Embedded vector visual strip at bottom of page 1 (zero third-party deps)
    p3_path = ROOT / "deliverables" / "final-3.json"
    ev_path = ROOT / "results" / "surrogate_eval.json"
    if p3_path.exists() or ev_path.exists():
        ops.append("0.5 w 0.80 0.77 0.72 RG 36 131 m 576 131 l S")
    if p3_path.exists():
        p3 = json.loads(p3_path.read_text(encoding="utf-8"))
        ops.extend(_draw_crossword_grid(p3, 44, 24, cell=10.5))
    if ev_path.exists():
        ev = json.loads(ev_path.read_text(encoding="utf-8"))
        ops.extend(_draw_calibration_bars(ev, 210, 36, width=200.0, height=70.0))
        td = ev.get("tier_diagnostics", {})
        meta_lines = [
            "Verification snapshot:",
            f"Model: {ev['model']}",
            f"Unseen days: n={len(ev['final_days'])}",
            f"Player SHA-256: {ev['player_sha256'][:12]}...",
            f"Cross-day repeats: {len(ev.get('cross_day_repeats_final', {}))}",
            f"Tier2={td.get('tier2_weight')} | Tier3={td.get('tier3_weight')}",
            "Zero pip dependencies (stdlib only)",
        ]
        my = 108
        for i, ml in enumerate(meta_lines):
            font = "/F2 6.8" if i == 0 else "/F1 6.2"
            ops.append(f"BT {font} Tf 0.18 0.16 0.14 rg 1 0 0 1 434 {my} Tm ({_esc_pdf(ml)}) Tj ET")
            my -= 10.5

    stream = "\n".join(ops).encode("latin-1")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R /F2 5 0 R /F3 6 0 R >> >> /Contents 7 0 R >> endobj\n",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >> endobj\n",
        b"6 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Courier >> endobj\n",
        f"7 0 obj << /Length {len(stream)} >> stream\n".encode("ascii") + stream + b"\nendstream endobj\n",
    ]
    pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(objs) + 1}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    pdf.extend(f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    out_path.write_bytes(bytes(pdf))


if __name__ == "__main__":
    md = (ROOT / "REPORT.md").read_text(encoding="utf-8")
    out = ROOT / "REPORT.pdf"
    render_pdf(md, out)
    print(f"Wrote {out} ({out.stat().st_size:,} bytes)")
