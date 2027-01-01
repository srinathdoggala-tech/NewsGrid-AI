"""Generate a clean one-page REPORT.pdf directly from REPORT.md using pure Python stdlib (PDF 1.4).

Run:
    python build_pdf.py
"""
import re
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _esc_pdf(text):
    # Replace common Unicode punctuation with clean ASCII equivalents for Helvetica Type1 encoding
    repl = {
        "\u2014": "--", "\u2013": "-", "\u2212": "-", "\u2192": "->", "\u00d7": "x",
        "\u2264": "<=", "\u2265": ">=", "\u2208": "in", "\u2018": "'", "\u2019": "'",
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


def render_pdf(md_text, out_path):
    # US Letter: 612 x 792 pt, crisp compact one-page layout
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
            for i, chunk in enumerate(textwrap.wrap(_strip_md(s[2:]), width=102)):
                lines.append(("body", ("- " if i == 0 else "  ") + chunk))
        else:
            for chunk in textwrap.wrap(_strip_md(s), width=105):
                lines.append(("body", chunk))

    y = 758
    ops = ["BT"]
    for kind, txt in lines:
        if y < 34:
            break
        if kind == "gap":
            y -= 4
            continue
        if kind == "h1":
            ops.append(f"/F2 13 Tf 1 0 0 1 38 {y} Tm ({_esc_pdf(txt)}) Tj")
            y -= 17
        elif kind == "h2":
            y -= 3
            ops.append(f"/F2 9.5 Tf 1 0 0 1 38 {y} Tm ({_esc_pdf(txt)}) Tj")
            y -= 12
        elif kind == "row":
            ops.append(f"/F3 7.5 Tf 1 0 0 1 42 {y} Tm ({_esc_pdf(txt)}) Tj")
            y -= 10
        else:
            ops.append(f"/F1 8 Tf 1 0 0 1 38 {y} Tm ({_esc_pdf(txt)}) Tj")
            y -= 10
    ops.append("ET")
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
