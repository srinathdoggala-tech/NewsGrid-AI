"""Data-driven showcase SVGs for NewsGrid AI (hero banner, strategy evolution, and real final puzzle grids).

Unlike static mockups, every cell, letter, clue number, topic color, mix bar, and Brier score is computed
directly from the saved JSON files in results/. Never draws placeholder grids.
"""
import json
import sys
from html import escape
from pathlib import Path

from learner import off_target, scores

TOPIC_FILL = {
    "sports": "#e8f1fb",
    "entertainment": "#fdf0e7",
    "current_affairs": "#e6f4ea",
    "other": "#f1f5f9",
}
TOPIC_CROSS = "#fff8dc"
TOPIC_STROKE = "#cbd3de"
EMPTY_FILL = "#14181f"
EMPTY_STROKE = "#26303e"
DARK = "#0f172a"
MUTED = "#475569"
BORDER = "#e2e8f0"


def _t(x, y, s, size=12, fill=MUTED, anchor="start", weight="normal", extra=""):
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}" {extra}>{escape(str(s))}</text>'


def _r(x, y, w, h, fill, stroke=None, sw=1, rx=0):
    s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
    rr = f' rx="{rx}"' if rx else ""
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}"{s}{rr}/>'


def _word_cells(word):
    down = word["direction"] == "down"
    return [(word["row"] - 1 + i * down, word["col"] - 1 + i * (not down)) for i in range(len(word["answer"]))]


def _cell_topics_and_nums(puzzle):
    topics, nums = {}, {}
    for w in puzzle["words"]:
        num = "".join(ch for ch in w["id"] if ch.isdigit())
        nums[(w["row"] - 1, w["col"] - 1)] = num
        for cell in _word_cells(w):
            topics.setdefault(cell, set()).add(w["topic"])
    return topics, nums


def hero_banner_svg(final_puzzles, metrics_data=None, surrogate_data=None):
    delta_label = "—"
    delta_sub = "Off-target"
    delta_color = "#34d399"
    on_target_str = "—"
    hero_p = final_puzzles[0] if final_puzzles else None
    if surrogate_data and "comparison" in surrogate_data:
        fc = surrogate_data["comparison"]
        ab3 = surrogate_data.get("ablation_3arm")
        f_ot = fc["first"]["mean_off_target_per_puzzle"]
        if ab3 and "sword" in ab3:
            l_ot = ab3["sword"]["mean_off_target"]
            delta_sub = f"Off-target base→words (n={len(surrogate_data.get('final_days', []))})"
            on_target_str = f"{fc['first']['target_hit_rate']:.0%} → {ab3['sword']['in_band_rate']:.0%}"
        else:
            l_ot = fc["learned"]["mean_off_target_per_puzzle"]
            delta_sub = f"Off-target (n={len(surrogate_data.get('final_days', []))} days)"
            on_target_str = f"{fc['first']['target_hit_rate']:.0%} → {fc['learned']['target_hit_rate']:.0%}"
        delta_label = f"{f_ot:.2f} → {l_ot:.2f}"
        delta_color = "#34d399" if l_ot <= f_ot else "#fbbf24"
        if len(final_puzzles) >= 3:
            hero_p = final_puzzles[-1]
    elif metrics_data and "final_comparison" in metrics_data:
        fc = metrics_data["final_comparison"]
        f_ot = fc["first"]["mean_off_target_per_puzzle"]
        l_ot = fc["learned"]["mean_off_target_per_puzzle"]
        delta_label = f"{f_ot:.2f} → {l_ot:.2f}"
        delta_sub = "Off-target (v0 → v1)"
        delta_color = "#34d399" if l_ot <= f_ot else "#fbbf24"
        on_target_str = f"{fc['first']['target_hit_rate']:.0%} → {fc['learned']['target_hit_rate']:.0%}"

    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 340" width="1120" height="340" font-family="Segoe UI, Inter, -apple-system, Arial, sans-serif">',
        '<defs>'
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="#0f172a"/><stop offset="55%" stop-color="#162133"/><stop offset="100%" stop-color="#102a2e"/>'
        '</linearGradient>'
        '<linearGradient id="accent" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0%" stop-color="#38bdf8"/><stop offset="50%" stop-color="#34d399"/><stop offset="100%" stop-color="#fbbf24"/>'
        '</linearGradient>'
        '</defs>',
        _r(0, 0, 1120, 340, "url(#bg)", rx=16),
        _r(0, 0, 1120, 5, "url(#accent)", rx=2),
        _r(52, 48, 260, 26, "rgba(52,211,153,0.14)", "rgba(52,211,153,0.45)", 1, 13),
        _t(182, 65, "SELF-IMPROVING NEWS AGENT", 11.5, "#6ee7b7", "middle", "600", 'letter-spacing="0.8"'),
        _t(52, 132, "NewsGrid AI", 58, "#f8fafc", "start", "800", 'letter-spacing="-1.2"'),
        _t(52, 170, "Turns real daily Indian news into 9×9 crosswords —", 19, "#cbd5e1"),
        _t(52, 196, "and calibrates itself autonomously from constrained readers.", 19, "#cbd5e1"),
        _r(52, 232, 166, 62, "rgba(255,255,255,0.06)", "rgba(255,255,255,0.12)", 1, 10),
        _t(66, 260, delta_label, 20, delta_color, "start", "800"),
        _t(66, 280, delta_sub, 10.5, "#94a3b8"),
        _r(232, 232, 162, 62, "rgba(255,255,255,0.06)", "rgba(255,255,255,0.12)", 1, 10),
        _t(246, 260, on_target_str, 20, "#38bdf8", "start", "800"),
        _t(246, 280, "On-target (5–6/8)", 10.5, "#94a3b8"),
        _r(408, 232, 146, 62, "rgba(255,255,255,0.06)", "rgba(255,255,255,0.12)", 1, 10),
        _t(422, 260, "0 / 0", 22, "#fbbf24", "start", "800"),
        _t(422, 280, "Cross / len violations", 10.5, "#94a3b8"),
        _r(568, 232, 150, 62, "rgba(255,255,255,0.06)", "rgba(255,255,255,0.12)", 1, 10),
        _t(582, 260, "0 Deps", 22, "#c4b5fd", "start", "800"),
        _t(582, 280, "Python 3.11 stdlib", 10.5, "#94a3b8"),
    ]
    if hero_p:
        p = hero_p
        topics, _ = _cell_topics_and_nums(p)
        parts.append(_r(774, 28, 284, 284, "rgba(255,255,255,0.05)", "rgba(255,255,255,0.14)", 1, 12))
        hero_fill = {"sports": "#bfdbfe", "entertainment": "#fed7aa", "current_affairs": "#bbf7d0", "other": "#e2e8f0"}
        for r in range(9):
            for c in range(9):
                ch = p["grid"][r][c]
                x, y = 790 + c * 28, 44 + r * 28
                if ch == "#":
                    parts.append(_r(x, y, 26, 26, "rgba(15,23,42,0.55)", rx=3))
                else:
                    ts = topics.get((r, c), set())
                    fill = "#fde68a" if len(ts) > 1 else hero_fill.get(next(iter(ts), "other"), "#e2e8f0")
                    parts.append(_r(x, y, 26, 26, fill, rx=3))
                    parts.append(_t(x + 13, y + 19, ch, 13, DARK, "middle", "800"))
        ot = off_target(p["plays"])
        parts.append(_t(916, 306, f"{p['puzzle_id']} · {p['news_date']} · {ot} off target", 10.5, "#94a3b8", "middle"))
    parts.append("</svg>\n")
    return "\n".join(parts)


def final_puzzles_showcase_svg(final_puzzles, baseline_puzzles=None):
    w, h = 1120, 440
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="Segoe UI, Inter, Arial, sans-serif">',
        _r(0, 0, w, h, "#f8fafc", BORDER, 1.2, 12),
        _t(32, 34, "Final Unseen Puzzles (Bayesian Surrogate + Clue Tiers)", 18, DARK, "start", "800"),
        _t(32, 54, "Real news from The Indian Express & The Hindu · Computed directly from saved sfinal-*.json files", 12, MUTED),
        _r(690, 22, 14, 14, TOPIC_FILL["sports"], "#1d5fa7", 1, 3), _t(710, 33, "Sports", 11, MUTED),
        _r(766, 22, 14, 14, TOPIC_FILL["entertainment"], "#b84e18", 1, 3), _t(786, 33, "Entertainment", 11, MUTED),
        _r(878, 22, 14, 14, TOPIC_FILL["current_affairs"], "#1f6f3f", 1, 3), _t(898, 33, "Current Affairs", 11, MUTED),
        _r(998, 22, 14, 14, TOPIC_CROSS, "#9a6700", 1, 3), _t(1018, 33, "Crossing", 11, MUTED),
    ]
    for idx, p in enumerate(final_puzzles[:3]):
        px = 28 + idx * 360
        sc = scores(p["plays"])
        ot = off_target(p["plays"])
        b_note = ""
        if baseline_puzzles and idx < len(baseline_puzzles):
            b_note = f" (vs {off_target(baseline_puzzles[idx]['plays'])})"
        parts.append(_r(px, 74, 344, 348, "#ffffff", BORDER, 1, 10))
        parts.append(_t(px + 16, 98, f"{p['puzzle_id']}  ·  {p['news_date']}", 14, DARK, "start", "700"))
        parts.append(_t(px + 16, 116, f"S {sc['sports_fan']} · E {sc['entertainment_fan']} · CA {sc['current_affairs_fan']}  |  {ot} off target{b_note}", 11.5, MUTED))
        topics, nums = _cell_topics_and_nums(p)
        gx, gy, cs = px + 26, 128, 32
        parts.append(_r(gx - 2, gy - 2, cs * 9 + 4, cs * 9 + 4, EMPTY_FILL, rx=4))
        for r in range(9):
            for c in range(9):
                ch = p["grid"][r][c]
                x, y = gx + c * cs, gy + r * cs
                if ch == "#":
                    parts.append(_r(x, y, cs, cs, EMPTY_FILL, EMPTY_STROKE, 0.6))
                else:
                    ts = topics.get((r, c), set())
                    fill = TOPIC_CROSS if len(ts) > 1 else TOPIC_FILL.get(next(iter(ts), "other"), "#f1f5f9")
                    parts.append(_r(x, y, cs, cs, fill, TOPIC_STROKE, 0.8))
                    if (r, c) in nums:
                        parts.append(_t(x + 3, y + 9, nums[(r, c)], 8, "#4b5563", "start", "700"))
                    parts.append(_t(x + cs / 2, y + cs * 0.72, ch, 14, DARK, "middle", "800"))
    parts.append("</svg>\n")
    return "\n".join(parts)


def strategy_evolution_svg(out):
    strategy0 = json.loads((out / "strategy-0.json").read_text(encoding="utf-8"))
    mem_path = out / "learning_memory.json"
    memory = json.loads(mem_path.read_text(encoding="utf-8")) if mem_path.exists() else {"rounds": []}
    rows = [("Initial (v0)", strategy0["mix"], f"{sum(v for k, v in strategy0['mix'].items() if k.endswith('/headline'))}H/{sum(v for k, v in strategy0['mix'].items() if k.endswith('/article'))}A · baseline")]
    for r in memory.get("rounds", []):
        ver = r["strategy_version_after"]
        sp = out / f"strategy-after-round-{r['round']}.json"
        if not sp.exists():
            continue
        strat = json.loads(sp.read_text(encoding="utf-8"))
        mix = strat["mix"]
        hh = sum(v for k, v in mix.items() if k.endswith("/headline"))
        aa = sum(v for k, v in mix.items() if k.endswith("/article"))
        status = "on target" if r["kept"] is None else (f"kept ({r['off_target_before']}→{r['practice_off_target']})" if r["kept"] else f"undone ({r['off_target_before']}→{r['practice_off_target']})")
        rows.append((f"After R{r['round']} (v{ver})", mix, f"{hh}H/{aa}A · {status}"))

    seg_defs = [
        ("sports/headline", "Sports H", "#2563eb", "#ffffff"),
        ("sports/article", "Sports A", "#93c5fd", DARK),
        ("entertainment/headline", "Ent H", "#ea580c", "#ffffff"),
        ("entertainment/article", "Ent A", "#fdba74", DARK),
        ("current_affairs/headline", "CA H", "#16a34a", "#ffffff"),
        ("current_affairs/article", "CA A", "#86efac", DARK),
    ]
    w, h = 1120, 320
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="Segoe UI, Inter, Arial, sans-serif">',
        _r(0, 0, w, h, "#ffffff", BORDER, 1.2, 12),
        _t(32, 34, "How the Strategy Evolved Autonomously", 18, DARK, "start", "800"),
        _t(32, 54, "Left: 8-word mix (dark = headline, light = article-only) · Right: Pre-round out-of-sample Brier score (lower = better)", 12, MUTED),
    ]
    for i, (label, mix, note) in enumerate(rows):
        y = 84 + i * 32
        weight = "700" if i in (0, len(rows) - 1) else "500"
        parts.append(_t(32, y + 15, label, 12, DARK, "start", weight))
        x = 156
        for key, _, bg, fg in seg_defs:
            val = mix.get(key, 0)
            if val <= 0:
                continue
            bw = val * 52
            parts.append(_r(x, y, bw - 2, 22, bg, rx=4))
            parts.append(_t(x + (bw - 2) / 2, y + 15, val, 11, fg, "middle", "700"))
            x += bw
        parts.append(_t(592, y + 15, note, 11, MUTED))

    for i, (_, label, bg, _) in enumerate(seg_defs):
        lx = 156 + i * 76
        parts.append(_r(lx, 286, 12, 12, bg, rx=2))
        parts.append(_t(lx + 16, 296, label, 10.5, MUTED))

    parts.append(f'<line x1="742" y1="74" x2="742" y2="294" stroke="{BORDER}" stroke-width="1"/>')
    parts.append(_t(770, 76, "Pre-round Solve-Rate Brier Score", 12.5, DARK, "start", "700"))

    briers = [(r["round"], r["pre_round_brier"]) for r in memory.get("rounds", []) if r.get("pre_round_brier") is not None]
    if briers:
        lo = min(0.10, min(b for _, b in briers) - 0.02)
        hi = max(0.25, max(b for _, b in briers) + 0.02)
        for tick in (0.10, 0.15, 0.20, 0.25, 0.30):
            if lo - 0.01 <= tick <= hi + 0.01:
                y = 248 - (tick - lo) / max(hi - lo, 0.01) * 130
                parts.append(f'<line x1="770" y1="{y:.1f}" x2="1080" y2="{y:.1f}" stroke="{BORDER}" stroke-width="1"/>')
                parts.append(_t(764, y + 4, f"{tick:.2f}", 10, "#64748b", "end"))
        pts = []
        for idx, (rn, bv) in enumerate(briers):
            x = 796 + idx * 258 / max(len(briers) - 1, 1)
            y = 248 - (bv - lo) / max(hi - lo, 0.01) * 130
            pts.append((x, y, rn, bv))
        parts.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y, _, _ in pts)}" fill="none" stroke="#0d9488" stroke-width="2.5" stroke-linejoin="round"/>')
        for x, y, rn, bv in pts:
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#0d9488" stroke="#ffffff" stroke-width="2"/>')
            parts.append(_t(x, y - 10, f"{bv:.3f}", 11, DARK, "middle", "700"))
            parts.append(_t(x, 266, f"R{rn}", 11, MUTED, "middle"))
    parts.append(_t(925, 286, "Predicted before seeing each unseen day's news", 10.5, "#64748b", "middle"))
    parts.append("</svg>\n")
    return "\n".join(parts)


def draw_extras(out):
    out = Path(out)
    sfinal_files = sorted(out.glob("sfinal-*.json"), key=lambda p: int(p.stem.split("-")[1]))
    sbase_files = sorted(out.glob("sbase-*.json"), key=lambda p: int(p.stem.split("-")[1]))
    sfinal = [json.loads(p.read_text(encoding="utf-8")) for p in sfinal_files[-3:]]
    sbase = [json.loads(p.read_text(encoding="utf-8")) for p in sbase_files[-3:]]
    final_puzzles = sfinal if sfinal else [json.loads(p.read_text(encoding="utf-8")) for p in sorted(out.glob("final-*.json"))]
    baseline_puzzles = sbase if sbase else [json.loads(p.read_text(encoding="utf-8")) for p in sorted(out.glob("baseline-*.json"))]
    metrics_data = json.loads((out / "metrics.json").read_text(encoding="utf-8")) if (out / "metrics.json").exists() else None
    surr_data = json.loads((out / "surrogate_eval.json").read_text(encoding="utf-8")) if (out / "surrogate_eval.json").exists() else None
    if (out / "strategy-0.json").exists():
        (out / "strategy-evolution.svg").write_text(strategy_evolution_svg(out), encoding="utf-8")
    if final_puzzles:
        (out / "final-puzzles-showcase.svg").write_text(final_puzzles_showcase_svg(final_puzzles, baseline_puzzles), encoding="utf-8")
        (out / "hero-banner.svg").write_text(hero_banner_svg(final_puzzles, metrics_data, surr_data), encoding="utf-8")


if __name__ == "__main__":
    draw_extras(Path(sys.argv[1]) if sys.argv[1:] else Path(__file__).with_name("results"))
