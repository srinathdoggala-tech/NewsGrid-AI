# First strategy against learned strategy

Same unseen days, 3 plays of each puzzle. Written by the code.

| Strategy | Persona | Solved, by day | Average | Plays on 5-6 |
|---|---|---|---|---|
| first | sports_fan | 6, 6, 5 / 8, 6, 6 / 6, 8, 7 | 6.4 | 6 of 9 |
| first | entertainment_fan | 6, 7, 6 / 7, 7, 5 / 8, 8, 8 | 6.9 | 3 of 9 |
| first | current_affairs_fan | 7, 7, 6 / 5, 7, 6 / 8, 8, 8 | 6.9 | 3 of 9 |
| learned | sports_fan | 6, 6, 6 / 6, 7, 6 / 8, 8, 7 | 6.7 | 5 of 9 |
| learned | entertainment_fan | 7, 7, 6 / 7, 7, 6 / 7, 7, 7 | 6.8 | 2 of 9 |
| learned | current_affairs_fan | 6, 6, 6 / 7, 7, 7 / 5, 6, 8 | 6.4 | 5 of 9 |

## Summary
- First strategy: mean off-target/puzzle = **2.56**, on-target rate = **44%** (12/27)
- Learned strategy: mean off-target/puzzle = **2.00**, on-target rate = **44%** (12/27)
- Delta (learned - first): off-target/puzzle = **-0.56** (95% paired bootstrap CI: `[-1.33, +0.22]`, sign-flip p = **0.3438**, n = 9 pairs), on-target rate = **+0%**
- Cross-day repeated answers in final puzzles: **0**

## First Play Each Day
- 2026-12-28: first **1** vs learned **1**
- 2026-12-29: first **3** vs learned **2**
- 2026-12-30: first **4** vs learned **3**
