# Improvement log

Written by the code. Target: each persona solves 5 or 6 of 8. "Off target" is how many words the three personas are away from that in total, so 0 is perfect.
Each round evaluates on a new day before updating (out-of-sample), then tests proposed changes on a same-day practice puzzle. True generalization is measured separately on unseen final days.

## Round 1: 2026-12-23

| Persona | Solved | Gave up |
|---|---|---|
| sports_fan | 5 of 8 | no |
| entertainment_fan | 6 of 8 | no |
| current_affairs_fan | 4 of 8 | no |

Made with strategy 0 (mix: `{'sports/headline': 1, 'sports/article': 2, 'entertainment/headline': 1, 'entertainment/article': 2, 'current_affairs/headline': 1, 'current_affairs/article': 1}`). Off target: **1**. Pre-round solve-rate Brier score: **0.250**.

**What went wrong:** Current affairs fan scored too low because article-level clues on unfamiliar topics were too obscure, while sports and entertainment fans hit their targets.

**Changes tried:**

- Changed the word mix: sports/article 2 to 1, entertainment/headline 1 to 0, current_affairs/article 1 to 3
- Added rule "Make article-level clues for current affairs more direct by focusing on the main event rather than minor background details." because Current affairs fan missed words relying on deeper article context, needing clearer focal points to reach the target score.

**Practice puzzle, same news:** {'sports_fan': 6, 'entertainment_fan': 4, 'current_affairs_fan': 4}, 2 off target (expected off-target 2.91 -> 2.19).

**Result:** Undone: the practice puzzle was 2 off target, against 1 before. The next round uses strategy 0. (30 Gemini calls)

## Round 2: 2026-12-24

| Persona | Solved | Gave up |
|---|---|---|
| sports_fan | 2 of 8 | yes |
| entertainment_fan | 4 of 8 | no |
| current_affairs_fan | 4 of 8 | no |

Made with strategy 0 (mix: `{'sports/headline': 1, 'sports/article': 2, 'entertainment/headline': 1, 'entertainment/article': 2, 'current_affairs/headline': 1, 'current_affairs/article': 1}`). Off target: **5**. Pre-round solve-rate Brier score: **0.235**.

**What went wrong:** All readers scored below their target range because article-level clues relied on obscure side details rather than main events, making them coin-flips.

**Changes tried:**

- Changed the word mix: sports/article 2 to 1, entertainment/article 2 to 1, current_affairs/headline 1 to 3
- Added rule "Make article-level clues more direct by focusing on the primary subject of the article rather than minor background details." because All readers missed multiple article-level questions because the clues pointed to obscure details instead of the core subject.

**Practice puzzle, same news:** {'sports_fan': 5, 'entertainment_fan': 6, 'current_affairs_fan': 6}, 0 off target (expected off-target 3.13 -> 1.53).

**Result:** Kept: the practice puzzle was 0 off target, against 5 before. The next round uses strategy 1. (28 Gemini calls)

## Round 3: 2026-12-25

| Persona | Solved | Gave up |
|---|---|---|
| sports_fan | 3 of 8 | yes |
| entertainment_fan | 4 of 8 | no |
| current_affairs_fan | 5 of 8 | no |

Made with strategy 1 (mix: `{'sports/headline': 1, 'sports/article': 1, 'entertainment/headline': 1, 'entertainment/article': 1, 'current_affairs/headline': 3, 'current_affairs/article': 1}`). Off target: **3**. Pre-round solve-rate Brier score: **0.144**.

**What went wrong:** The sports and entertainment fans scored below their target range due to article-level clues requiring deep context and headline clues being occasionally obscure.

**Changes tried:**

- Changed the word mix: sports/headline 1 to 3, current_affairs/headline 3 to 2, current_affairs/article 1 to 0
- Changed rule "Make article-level clues more direct by focusing on the primary subject of the article rather than minor background details." to "Make article-level clues rely explicitly on the core outcome of the story rather than side details so that readers who followed the news can solve them." because Readers struggled with article-level clues because they relied on obscure background details instead of the primary subject.

**Practice puzzle, same news:** {'sports_fan': 5, 'entertainment_fan': 4, 'current_affairs_fan': 5}, 1 off target (expected off-target 1.45 -> 1.22).

**Result:** Kept: the practice puzzle was 1 off target, against 3 before. The next round uses strategy 2. (30 Gemini calls)

## Round 4: 2026-12-26

| Persona | Solved | Gave up |
|---|---|---|
| sports_fan | 7 of 8 | no |
| entertainment_fan | 6 of 8 | no |
| current_affairs_fan | 7 of 8 | no |

Made with strategy 2 (mix: `{'sports/headline': 3, 'sports/article': 1, 'entertainment/headline': 1, 'entertainment/article': 1, 'current_affairs/headline': 2, 'current_affairs/article': 0}`). Off target: **2**. Pre-round solve-rate Brier score: **0.147**.

**What went wrong:** All readers scored slightly above the target range, solving 6 or 7 out of 8 words, indicating that headline-level clues gave away too much information.

**Changes tried:**

- Changed the word mix: sports/headline 3 to 2, entertainment/headline 1 to 0, entertainment/article 1 to 2, current_affairs/headline 2 to 3
- Changed rule "Make article-level clues rely explicitly on the core outcome of the story rather than side details so that readers who followed the news can solve them." to "Make article-level clues rely explicitly on the core outcome of the story rather than side details, and make headline-level clues slightly more subtle to reduce easy solves." because Readers solved almost all headline-level clues easily, pushing their scores above the target range of 5 to 6 words.

**Practice puzzle, same news:** {'sports_fan': 6, 'entertainment_fan': 5, 'current_affairs_fan': 5}, 0 off target (expected off-target 1.37 -> 1.25).

**Result:** Kept: the practice puzzle was 0 off target, against 2 before. The next round uses strategy 3. (28 Gemini calls)

## Round 5: 2026-12-27

| Persona | Solved | Gave up |
|---|---|---|
| sports_fan | 3 of 8 | yes |
| entertainment_fan | 6 of 8 | no |
| current_affairs_fan | 4 of 8 | no |

Made with strategy 3 (mix: `{'sports/headline': 2, 'sports/article': 1, 'entertainment/headline': 0, 'entertainment/article': 2, 'current_affairs/headline': 3, 'current_affairs/article': 0}`). Off target: **3**. Pre-round solve-rate Brier score: **0.175**.

**What went wrong:** Sports fan and current affairs fan scored below the target range because headline clues were made too subtle and article clues remained too obscure.

**Changes tried:**

- Changed the word mix: entertainment/headline 0 to 1, entertainment/article 2 to 1
- Changed rule "Make article-level clues rely explicitly on the core outcome of the story rather than side details, and make headline-level clues slightly more subtle to reduce easy solves." to "Make article-level clues focus directly on the central subject of the story rather than side details, and make headline-level clues straightforward to ensure reliable solves." because The previous attempt to make headline clues subtle caused unnecessary misses for non-expert readers, while article clues remained too obscure to solve.

**Practice puzzle, same news:** {'sports_fan': 5, 'entertainment_fan': 4, 'current_affairs_fan': 4}, 2 off target (expected off-target 1.37 -> 1.17).

**Result:** Kept: the practice puzzle was 2 off target, against 3 before. The next round uses strategy 4. (25 Gemini calls)
