# First strategy against learned strategy

Same unseen days, 3 plays of each puzzle. Written by the code.

| Strategy | Persona | Solved, by day | Average | Plays on 5-6 |
|---|---|---|---|---|
| first | sports_fan | 7, 6, 5 / 6, 5, 5 / 7, 7, 7 | 6.1 | 5 of 9 |
| first | entertainment_fan | 6, 6, 6 / 5, 5, 5 / 6, 6, 6 | 5.7 | 9 of 9 |
| first | current_affairs_fan | 5, 6, 5 / 5, 6, 6 / 6, 6, 6 | 5.7 | 9 of 9 |
| learned | sports_fan | 7, 8, 6 / 6, 6, 6 / 8, 8, 8 | 7.0 | 4 of 9 |
| learned | entertainment_fan | 6, 6, 6 / 8, 7, 7 / 7, 7, 7 | 6.8 | 3 of 9 |
| learned | current_affairs_fan | 7, 7, 8 / 7, 7, 7 / 8, 8, 7 | 7.3 | 0 of 9 |

## Summary
- First strategy: mean off-target/puzzle = **0.44**, on-target rate = **85%** (23/27)
- Learned strategy: mean off-target/puzzle = **3.11**, on-target rate = **26%** (7/27)
- Delta (learned - first): off-target/puzzle = **+2.67** (95% paired bootstrap CI: `[+2.00, +3.22]`, sign-flip p = **0.0039**, n = 9 replay pairs across 3 days), on-target rate = **-59%**
- Day-level mean off-target (`n = 3` distinct puzzles): 2026-12-30: 0.33 vs 2.33 (+2.00); 2026-12-31: 0.00 vs 2.33 (+2.33); 2027-01-01: 1.00 vs 4.67 (+3.67)
- Cross-day repeated answers in final puzzles: **0**

## First Play Each Day
- 2026-12-30: first **1** vs learned **2**
- 2026-12-31: first **0** vs learned **3**
- 2027-01-01: first **1** vs learned **5**
