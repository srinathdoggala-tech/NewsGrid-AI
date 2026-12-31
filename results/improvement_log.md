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

## Round 2: 2026-12-24

| Persona | Solved | Gave up |
|---|---|---|
| sports_fan | 6 of 8 | no |
| entertainment_fan | 6 of 8 | no |
| current_affairs_fan | 6 of 8 | no |

Made with strategy 0 (mix: `{'sports/headline': 1, 'sports/article': 2, 'entertainment/headline': 1, 'entertainment/article': 2, 'current_affairs/headline': 1, 'current_affairs/article': 1}`). Off target: **0**. Pre-round solve-rate Brier score: **0.191**.

**Result:** On target, so nothing was changed. The next round uses strategy 0. (19 Gemini calls)

## Round 3: 2026-12-25

| Persona | Solved | Gave up |
|---|---|---|
| sports_fan | 5 of 8 | no |
| entertainment_fan | 7 of 8 | no |
| current_affairs_fan | 5 of 8 | no |

Made with strategy 0 (mix: `{'sports/headline': 1, 'sports/article': 2, 'entertainment/headline': 1, 'entertainment/article': 2, 'current_affairs/headline': 1, 'current_affairs/article': 1}`). Off target: **1**. Pre-round solve-rate Brier score: **0.225**.

**What went wrong:** The entertainment clues are currently too easy, leading the entertainment_fan to over-solve, while specific article-level clues like 4D and 7A rely too much on niche outside knowledge rather than the text of the articles themselves, causing inconsistent solving patterns.

**Changes tried:**

- Changed the word mix: entertainment/article 2 to 1, current_affairs/headline 1 to 2
- Added rule "Clues for entertainment-based article words must rely solely on the headline-level facts or widely reported main events within the story to prevent excessive difficulty for non-specialists." because The entertainment_fan solved 7/8 words, making it too easy; adding this constraint ensures that entertainment answers are more accessible as headlines, reducing reliance on obscure film trivia while maintaining fairness.
- Added rule "For article-level clues across all topics, ensure the clue implies a specific detail directly confirmed by the article's main narrative arc rather than secondary context or external historical facts." because Current article-level clues like 2D led to guessing errors because they relied on specific background details (Mehmood's farmhouse) rather than the main focus of the article, causing unnecessary ambiguity for readers who read the full text.

**Practice puzzle, same news:** {'sports_fan': 8, 'entertainment_fan': 6, 'current_affairs_fan': 6}, 2 off target (expected off-target 1.87 -> 1.66).

**Result:** Undone: the practice puzzle was 2 off target, against 1 before. The next round uses strategy 0. (29 Gemini calls)

## Round 4: 2026-12-26

| Persona | Solved | Gave up |
|---|---|---|
| sports_fan | 7 of 8 | no |
| entertainment_fan | 7 of 8 | no |
| current_affairs_fan | 4 of 8 | no |

Made with strategy 0 (mix: `{'sports/headline': 1, 'sports/article': 2, 'entertainment/headline': 1, 'entertainment/article': 2, 'current_affairs/headline': 1, 'current_affairs/article': 1}`). Off target: **3**. Pre-round solve-rate Brier score: **0.158**.

**What went wrong:** The puzzle is currently too easy for general readers and too difficult for the current_affairs specialist, suggesting clues need to be tightened for general interest and clarified for specialized knowledge.

**Changes tried:**

- Changed the word mix: entertainment/headline 1 to 2, entertainment/article 2 to 1, current_affairs/headline 1 to 2, current_affairs/article 1 to 0
- Added rule "Clues derived from article-level text for topics outside a reader's primary interest must reference only the primary subject or headline-confirmed outcomes of the story to ensure solvability for non-specialists." because General readers are guessing wildly on article-level details outside their main interest; restricting clues to primary story elements ensures these remain within reach rather than being luck-based coin flips.
- Added rule "Clues for article-level words within a reader's primary topic must focus on specific narrative details or key participants mentioned in the full text to differentiate the specialist experience from general headline reading." because Current_affairs_fan struggled with article-level concepts, implying that the clues were either too vague or required external knowledge rather than testing engagement with the actual full-text content.

**Practice puzzle, same news:** {'sports_fan': 8, 'entertainment_fan': 7, 'current_affairs_fan': 8}, 5 off target (expected off-target 1.91 -> 1.72).

**Result:** Undone: the practice puzzle was 5 off target, against 3 before. The next round uses strategy 0. (38 Gemini calls)

## Round 5: 2026-12-27

| Persona | Solved | Gave up |
|---|---|---|
| sports_fan | 7 of 8 | no |
| entertainment_fan | 5 of 8 | no |
| current_affairs_fan | 4 of 8 | no |

Made with strategy 0 (mix: `{'sports/headline': 1, 'sports/article': 2, 'entertainment/headline': 1, 'entertainment/article': 2, 'current_affairs/headline': 1, 'current_affairs/article': 1}`). Off target: **2**. Pre-round solve-rate Brier score: **0.142**.

**What went wrong:** The puzzle is currently too easy for the sports fan and too difficult for the current affairs fan, suggesting that article-level clues need to be better calibrated to specific reader interest levels rather than using a uniform difficulty.

**Changes tried:**

- Changed the word mix: current_affairs/headline 1 to 2, current_affairs/article 1 to 0
- Added rule "For article-level clues, ensure the answer is a central entity or major outcome directly linked to the headline to prevent random guessing by non-specialist readers." because Generalists are failing at article-level clues like 4A and 4D because the facts are too deep in the text; restricting these to headline-linked outcomes helps general readers without punishing specialists who know the core story.
- Added rule "For readers in their primary topic, article-level clues must include a specific supporting detail or secondary participant mentioned in the full text to increase difficulty for the expert reader." because The sports fan is solving too many, likely because current article-level clues are too broad; forcing these clues to require specific narrative details from the full text will sharpen the challenge for the sports fan while remaining solvable for those who actually read the article.

**Practice puzzle, same news:** {'sports_fan': 7, 'entertainment_fan': 6, 'current_affairs_fan': 6}, 1 off target (expected off-target 1.82 -> 1.78).

**Result:** Kept: the practice puzzle was 1 off target, against 2 before. The next round uses strategy 1. (36 Gemini calls)
