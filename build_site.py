"""Build zero-server standalone deliverables/play.html, GitHub Pages docs/index.html, and results/SHA256SUMS.json (stdlib only).

Run:
    python build_site.py
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
DASH = ROOT / "dashboard"
DELIV = ROOT / "deliverables"
DOCS = ROOT / "docs"


def write_checksums():
    """Write results/SHA256SUMS.json covering all saved puzzles, deliverables, reports, and metrics."""
    import player
    targets = sorted(
        list(RESULTS.glob("*.json"))
        + list(RESULTS.glob("*.md"))
        + list(DELIV.glob("*.json"))
        + list(DELIV.glob("*.md"))
        + [ROOT / "REPORT.md", ROOT / "REPORT.pdf", ROOT / "check_puzzle.py"]
    )
    files = {}
    for p in targets:
        if p.exists() and p.name != "SHA256SUMS.json":
            rel = p.relative_to(ROOT).as_posix()
            files[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    payload = {
        "player_sha256": player.player_fingerprint(),
        "file_count": len(files),
        "files": files,
    }
    out = RESULTS / "SHA256SUMS.json"
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return out


def build_standalone_html():
    """Bundle tokens.css, Hairline kernel/figure, dashboard JS, and live results/*.json into deliverables/play.html and docs/index.html."""
    DELIV.mkdir(exist_ok=True)
    DOCS.mkdir(exist_ok=True)
    html = (DASH / "index.html").read_text(encoding="utf-8")
    css = (ROOT / "tokens.css").read_text(encoding="utf-8")
    kernel = (DASH / "hairline-kernel.js").read_text(encoding="utf-8")
    figure = (DASH / "crossword-figure.js").read_text(encoding="utf-8")
    app_js = (DASH / "dashboard.js").read_text(encoding="utf-8")

    data = {}
    for jf in sorted(RESULTS.glob("*.json")):
        if jf.name in ("state.json", "SHA256SUMS.json", "surrogate_state.json"):
            continue
        data[jf.name] = json.loads(jf.read_text(encoding="utf-8"))

    data_blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = html.replace('<link rel="stylesheet" href="../tokens.css">', f"<style>\n{css}\n</style>")
    html = html.replace('<script src="hairline-kernel.js"></script>', f"<script>\nwindow.__NEWSGRID_DATA__ = {data_blob};\n</script>\n<script>\n{kernel}\n</script>")
    html = html.replace('<script src="crossword-figure.js"></script>', f"<script>\n{figure}\n</script>")
    html = html.replace('<script src="dashboard.js"></script>', f"<script>\n{app_js}\n</script>")

    out = DELIV / "play.html"
    out.write_text(html, encoding="utf-8")

    # GitHub Pages mirror: rewrite relative ../ links to GitHub repo URLs so every doc link resolves live
    pages_html = html.replace(
        'href="../REPORT.md"', 'href="https://github.com/srinathdoggala-tech/NewsGrid-AI/blob/main/REPORT.md"'
    ).replace(
        'href="../REPORT.pdf"', 'href="https://github.com/srinathdoggala-tech/NewsGrid-AI/blob/main/REPORT.pdf"'
    ).replace(
        'href="../results/', 'href="https://github.com/srinathdoggala-tech/NewsGrid-AI/blob/main/results/'
    )
    (DOCS / "index.html").write_text(pages_html, encoding="utf-8")
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")
    return out, len(data)


if __name__ == "__main__":
    out_html, n_json = build_standalone_html()
    chk = write_checksums()
    print(f"Built {out_html} ({out_html.stat().st_size:,} bytes, {n_json} JSON datasets inlined) + docs/index.html")
    print(f"Wrote {chk}")
