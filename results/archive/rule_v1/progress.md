# How the creator did

Drawn by the code from the saved results. The full story is in [improvement_log.md](improvement_log.md).

![Words solved in each round](solved.svg)

![Words off target in each round](off_target.svg)

| Round | News day | Sports fan | Entertainment fan | Current affairs fan | Off target |
|---|---|---|---|---|---|
| 1 | 2026-12-23 | 5 | 6 | 5 | 0 |
| 2 | 2026-12-24 | 6 | 6 | 6 | 0 |
| 3 | 2026-12-25 | 5 | 7 | 5 | 1 |
| 4 | 2026-12-26 | 7 | 7 | 4 | 3 |
| 5 | 2026-12-27 | 7 | 5 | 4 | 2 |

## What it changed

- Round 3: Changed the word mix: entertainment/article 2 to 1, current_affairs/headline 1 to 2; Added rule "Clues for entertainment-based article words must rely solely on the headline-level facts or widely reported main events within the story to prevent excessive difficulty for non-specialists." because The entertainment_fan solved 7/8 words, making it too easy; adding this constraint ensures that entertainment answers are more accessible as headlines, reducing reliance on obscure film trivia while maintaining fairness.; Added rule "For article-level clues across all topics, ensure the clue implies a specific detail directly confirmed by the article's main narrative arc rather than secondary context or external historical facts." because Current article-level clues like 2D led to guessing errors because they relied on specific background details (Mehmood's farmhouse) rather than the main focus of the article, causing unnecessary ambiguity for readers who read the full text.. Undone: the practice puzzle was 2 off target, against 1 before.
- Round 4: Changed the word mix: entertainment/headline 1 to 2, entertainment/article 2 to 1, current_affairs/headline 1 to 2, current_affairs/article 1 to 0; Added rule "Clues derived from article-level text for topics outside a reader's primary interest must reference only the primary subject or headline-confirmed outcomes of the story to ensure solvability for non-specialists." because General readers are guessing wildly on article-level details outside their main interest; restricting clues to primary story elements ensures these remain within reach rather than being luck-based coin flips.; Added rule "Clues for article-level words within a reader's primary topic must focus on specific narrative details or key participants mentioned in the full text to differentiate the specialist experience from general headline reading." because Current_affairs_fan struggled with article-level concepts, implying that the clues were either too vague or required external knowledge rather than testing engagement with the actual full-text content.. Undone: the practice puzzle was 5 off target, against 3 before.
- Round 5: Changed the word mix: current_affairs/headline 1 to 2, current_affairs/article 1 to 0; Added rule "For article-level clues, ensure the answer is a central entity or major outcome directly linked to the headline to prevent random guessing by non-specialist readers." because Generalists are failing at article-level clues like 4A and 4D because the facts are too deep in the text; restricting these to headline-linked outcomes helps general readers without punishing specialists who know the core story.; Added rule "For readers in their primary topic, article-level clues must include a specific supporting detail or secondary participant mentioned in the full text to increase difficulty for the expert reader." because The sports fan is solving too many, likely because current article-level clues are too broad; forcing these clues to require specific narrative details from the full text will sharpen the challenge for the sports fan while remaining solvable for those who actually read the article.. Kept: the practice puzzle was 1 off target, against 2 before.

A round that isn't listed changed nothing.

## Did it really improve?

Rounds use different news, so a score can move because a day was easier. Here both creators get the same days.

![First creator against learned creator](comparison.svg)

The numbers are in [comparison.md](comparison.md).
