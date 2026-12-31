# How the creator did

Drawn by the code from the saved results. The full story is in [improvement_log.md](improvement_log.md).

![Words solved in each round](solved.svg)

![Words off target in each round](off_target.svg)

| Round | News day | Sports fan | Entertainment fan | Current affairs fan | Off target |
|---|---|---|---|---|---|
| 1 | 2026-12-23 | 5 | 6 | 5 | 0 |
| 2 | 2026-12-24 | 6 | 6 | 6 | 0 |
| 3 | 2026-12-25 | 5 | 7 | 5 | 1 |

## What it changed

- Round 3: Changed the word mix: entertainment/article 2 to 1, current_affairs/headline 1 to 2; Added rule "Clues for entertainment-based article words must rely solely on the headline-level facts or widely reported main events within the story to prevent excessive difficulty for non-specialists." because The entertainment_fan solved 7/8 words, making it too easy; adding this constraint ensures that entertainment answers are more accessible as headlines, reducing reliance on obscure film trivia while maintaining fairness.; Added rule "For article-level clues across all topics, ensure the clue implies a specific detail directly confirmed by the article's main narrative arc rather than secondary context or external historical facts." because Current article-level clues like 2D led to guessing errors because they relied on specific background details (Mehmood's farmhouse) rather than the main focus of the article, causing unnecessary ambiguity for readers who read the full text.. Undone: the practice puzzle was 2 off target, against 1 before.

A round that isn't listed changed nothing.
