# Improvement log

Written by the code. Target: each persona solves 5 or 6 of 8. "Off target" is how many words the three personas are away from that in total, so 0 is perfect.
Each round evaluates on a new day before updating (out-of-sample), then tests proposed changes on a same-day practice puzzle. True generalization is measured separately on unseen final days.

## Round 1: 2026-12-23

| Persona | Solved | Gave up |
|---|---|---|
| sports_fan | 5 of 8 | no |
| entertainment_fan | 6 of 8 | no |
| current_affairs_fan | 5 of 8 | no |

Made with strategy 0 (mix: `{'sports/headline': 1, 'sports/article': 2, 'entertainment/headline': 1, 'entertainment/article': 2, 'current_affairs/headline': 1, 'current_affairs/article': 1}`). Off target: **0**. Pre-round solve-rate Brier score: **0.250**.

**Result:** On target, so nothing was changed. The next round uses strategy 0. (20 Gemini calls)
