# Submission Deliverables — NewsGrid AI

This folder contains the exact self-contained submission packet for the **dubdub AI Engineer (Intern – Content Engine)** assignment.

| File | Description | Verification |
|---|---|---|
| `final-1.json` | Unseen puzzle for **`2026-12-30` IST** (`puzzle_id: "final-1"`) | `python check_puzzle.py deliverables/final-1.json` |
| `final-2.json` | Unseen puzzle for **`2026-12-31` IST** (`puzzle_id: "final-2"`) | `python check_puzzle.py deliverables/final-2.json` |
| `final-3.json` | Unseen puzzle for **`2027-01-01` IST** (`puzzle_id: "final-3"`) | `python check_puzzle.py deliverables/final-3.json` |
| `improvement_log.md` | Machine-written per-round log generated directly by `surrogate_run.py` | Regenerated at `$0` by `python surrogate_run.py --replay` |
| `play.html` | Zero-server interactive 9×9 crossword player & evaluation ledger | Double-click locally, or visit live GitHub Pages URL |

One-page engineering report: [`../REPORT.pdf`](../REPORT.pdf) · [`../REPORT.md`](../REPORT.md)
Live demo: https://srinathdoggala-tech.github.io/NewsGrid-AI/
Repository: https://github.com/srinathdoggala-tech/NewsGrid-AI

## Verify Everything Offline (`$0`, Zero Pip Packages)
```bash
python check_puzzle.py deliverables/final-1.json deliverables/final-2.json deliverables/final-3.json
python surrogate_run.py --replay
python retrieval_check.py
```
