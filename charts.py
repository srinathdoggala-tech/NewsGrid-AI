"""Draws the results as SVG charts and gathers them in results/progress.md. run.py does this by itself; or: python charts.py"""
import json
import sys
from collections import Counter
from html import escape
from pathlib import Path

from check_puzzle import LIMIT
from learner import HIGH, LOW, off_target, scores

INK, SOFT, GRID, BLUE, ORANGE, BAND = "#191919", "#666666", "#e6e6e6", "#257de0", "#f47230", "#e3f3e6"
W, H, TOP, BOTTOM = 760, 320, 90, 262
NAMES = {p: p.replace("_", " ").capitalize() for p in LIMIT}


def text(x, y, words, size=12, color=SOFT, anchor="middle", weight="normal"):
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}">{escape(str(words))}</text>'


def line(x1, y1, x2, y2, color=GRID, width=1):
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{width}"/>'


def dot(x, y, color):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{color}" stroke="#ffffff" stroke-width="2"/>'


def svg(title, subtitle, marks):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
            f'aria-label="{escape(title)}" font-family="Segoe UI, Arial, sans-serif"><rect width="{W}" height="{H}" fill="#ffffff"/>'
            + text(20, 28, title, 17, INK, "start", "600") + text(20, 48, subtitle, 12, SOFT, "start") + "".join(marks) + "</svg>\n")


def solved_y(n):
    return BOTTOM - n * (BOTTOM - TOP) / 8


def panels():
    """One small chart per persona, sharing a 0-8 scale with the target shaded."""
    marks, lefts = [], {}
    for i, persona in enumerate(LIMIT):
        left = lefts[persona] = 40 + i * 240
        marks.append(f'<rect x="{left}" y="{solved_y(HIGH + .5):.1f}" width="210" height="{solved_y(LOW - .5) - solved_y(HIGH + .5):.1f}" fill="{BAND}"/>')
        marks += [line(left, solved_y(n), left + 210, solved_y(n)) + text(left - 8, solved_y(n) + 4, n, 11, anchor="end") for n in (0, 2, 4, 6, 8)]
        marks.append(text(left, 76, NAMES[persona], 13, INK, "start", "600"))
    return marks, lefts


def solved_chart(rounds):
    marks, lefts = panels()
    for persona, left in lefts.items():
        points = [(left + 20 + i * 170 / max(len(rounds) - 1, 1), solved_y(scores(r["plays"])[persona])) for i, r in enumerate(rounds)]
        marks.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in points)}" fill="none" stroke="{BLUE}" stroke-width="2" stroke-linejoin="round"/>')
        marks += [dot(x, y, BLUE) + text(x, BOTTOM + 18, n) for n, (x, y) in enumerate(points, 1)]
        marks.append(text(left + 105, BOTTOM + 38, "Round"))
    return svg("Words solved in each round", f"Out of 8. Green is the target, {LOW} or {HIGH}. Each round uses a different day's news.", marks)


def off_target_chart(rounds):
    values = [off_target(r["plays"]) for r in rounds]
    top, marks, slot = max(4, *values), [], 700 / max(len(rounds), 1)
    for i, (r, value) in enumerate(zip(rounds, values)):
        x, y = 40 + slot * (i + .5), BOTTOM - value * (BOTTOM - TOP) / top
        if value:
            marks.append(f'<path d="M{x - 12:.1f},{BOTTOM} V{y + 4:.1f} q0,-4 4,-4 h16 q4,0 4,4 V{BOTTOM} z" fill="{BLUE}"/>')
        marks += [text(x, y - 8, value, 13, INK, weight="600"), text(x, BOTTOM + 18, f"Round {i + 1}", 12, INK), text(x, BOTTOM + 36, r["news_date"], 11)]
    return svg("Words off target in each round", f"How far the three personas were from {LOW}-{HIGH}, added up. Lower is better; 0 is perfect.",
               [line(40, BOTTOM, 740, BOTTOM), *marks])


def comparison_chart(days):
    marks, lefts = panels()
    for persona, left in lefts.items():
        for x, name, color in ((left + 55, "first", ORANGE), (left + 155, "learned", BLUE)):
            plays = [s[persona] for d in days for s in d[name]]
            for solved, count in Counter(plays).items():
                marks += [dot(x + (i - (count - 1) / 2) * min(11, 90 / count), solved_y(solved), color) for i in range(count)]
            marks += [text(x, BOTTOM + 18, name.capitalize(), 12, INK), text(x, BOTTOM + 36, f"{sum(LOW <= s <= HIGH for s in plays)} of {len(plays)} on target")]
    return svg("First creator against learned creator, on the same unseen days",
               f"Each dot is one play: words solved out of 8. Green is the target, {LOW} or {HIGH}.", marks)


def draw(out):
    def load(pattern):
        return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(out.glob(pattern))]

    rounds, days = load("round-*.json"), load("compare-*.json")
    history = load("state.json")[0]["history"]
    page = ["# How the creator did\n", "Drawn by the code from the saved results. The full story is in [improvement_log.md](improvement_log.md).\n",
            "![Words solved in each round](solved.svg)\n", "![Words off target in each round](off_target.svg)\n",
            f"| Round | News day | {' | '.join(NAMES.values())} | Off target |", "|---|---|---|---|---|---|"]
    for n, r in enumerate(rounds, 1):
        page.append(f"| {n} | {r['news_date']} | {' | '.join(str(scores(r['plays'])[p]) for p in LIMIT)} | {off_target(r['plays'])} |")
    page += ["\n## What it changed\n", *[f"- {h}" for h in history], "\nA round that isn't listed changed nothing."]
    (out / "solved.svg").write_text(solved_chart(rounds), encoding="utf-8")
    (out / "off_target.svg").write_text(off_target_chart(rounds), encoding="utf-8")
    if days:
        (out / "comparison.svg").write_text(comparison_chart(days), encoding="utf-8")
        page += ["\n## Did it really improve?\n", "Rounds use different news, so a score can move because a day was easier. Here both creators get the same days.\n",
                 "![First creator against learned creator](comparison.svg)\n", "The numbers are in [comparison.md](comparison.md)."]
    (out / "progress.md").write_text("\n".join(page) + "\n", encoding="utf-8")


if __name__ == "__main__":
    draw(Path(sys.argv[1]) if sys.argv[1:] else Path(__file__).with_name("results"))
