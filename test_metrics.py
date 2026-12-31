"""Run: python test_metrics.py (offline tests for metrics, RSS JSON-LD parsing, leak checks, calibration, and backtracking)"""
import json

import creator
import grid
import learner
import metrics
import news

# Morphological and stem leak checks
assert creator._leaks("MERGER", "Two rival banks merging")
assert creator._leaks("SINGER", "Pop star singing at stadium")
assert creator._leaks("AIRLINES", "Low-cost airline group")
assert creator._leaks("TRAILER", "A tra iler drops")
assert not creator._leaks("ACTOR", "Performer making his directing debut")
assert not creator._leaks("SERIES", "India beat England in this")
assert not creator._leaks("WICKET", "It fell on the last ball to seal a one-run win")

# JSON-LD article extraction + UTC date normalization
html_doc = """
<html><head>
<script type="application/ld+json">
{"@context":"https://schema.org","@graph":[{"@type":"WebSite","name":"Example"},
{"@type":"NewsArticle","headline":"India wins thrilling Test match",
"datePublished":"2026-12-30T09:30:05+05:30",
"articleBody":"India won the match on the fifth day in Melbourne. The bowlers led the chase as the crowd cheered the team."}]}
</script>
</head><body></body></html>
"""
head, body, pub = news.extract_jsonld_article(html_doc)
assert head == "India wins thrilling Test match"
assert pub == "2026-12-30"
assert "Melbourne" in body

# Date crosses midnight IST -> UTC correctly
html_utc_shift = '<script type="application/ld+json">{"@type":"NewsArticle","datePublished":"2026-12-30T01:00:00+05:30","articleBody":"The team played well in the game and the fans loved the win."}</script>'
_, _, pub_shifted = news.extract_jsonld_article(html_utc_shift)
assert pub_shifted == "2026-12-29", pub_shifted

# RSS feed item filtering by exact UTC date
rss_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
<item><title>Right day</title><link>https://example.com/a</link><pubDate>Wed, 30 Dec 2026 10:00:00 +0000</pubDate></item>
<item><title>Wrong day</title><link>https://example.com/b</link><pubDate>Tue, 29 Dec 2026 23:00:00 +0000</pubDate></item>
<item><title>IST right UTC wrong</title><link>https://example.com/c</link><pubDate>Wed, 30 Dec 2026 02:00:00 +0530</pubDate></item>
</channel></rss>"""
items = news._parse_feed_items(rss_xml, "sports", "Test", "2026-12-30")
assert [i["title"] for i in items] == ["Right day"]

# Backtracking fallback builds a valid grid for a tight pool
tight = {"ABCDEFG": "a", "AXBXCXD": "a", "AYBYCYD": "a", "AZBZCZD": "a", "BBBBBB": "a", "CCCCCC": "a", "DDDDDD": "a", "EEEEEE": "a"}
# Standard valid check: tight real words
tight2 = {"WICKET": "s", "MEDAL": "s", "CRICKET": "s", "BUDGET": "c", "MERGER": "c", "ACTOR": "e", "SINGER": "e", "TRAILER": "e"}
need2 = {"s": 3, "c": 2, "e": 3}
built = grid.build(tight2, need2, seed=0, tries=0, use_backtrack=True)
assert built is not None and len(built["words"]) == 8

# Brier calibration score
ev = [["sports_fan", "sports/headline", True], ["sports_fan", "entertainment/article", False]]
assert abs(learner.brier_score(ev, {("sports_fan", "sports/headline"): 1.0, ("sports_fan", "entertainment/article"): 0.0})) < 1e-9
assert abs(learner.brier_score(ev, {("sports_fan", "sports/headline"): 0.5, ("sports_fan", "entertainment/article"): 0.5}) - 0.25) < 1e-9

# Best mix allows count=4 for a single kind within topic bounds 2..4
skewed = [["sports_fan", "sports/headline", True], ["entertainment_fan", "sports/headline", True],
          ["current_affairs_fan", "sports/headline", True], ["sports_fan", "sports/article", False],
          ["entertainment_fan", "sports/article", False], ["current_affairs_fan", "sports/article", False]] * 8
base_mix = json.load(open("strategy.json", encoding="utf-8"))["mix"]
moved = learner.best_mix(base_mix, [skewed])
assert sum(moved.values()) == 8
assert moved["sports/headline"] >= base_mix["sports/headline"]

# Puzzle & comparison metrics
sample = json.load(open("sample_puzzle.json", encoding="utf-8"))
m = metrics.puzzle_metrics(sample)
assert m["off_target"] == 0 and m["target_hits"] == 3 and m["leak_free_rate"] == 1.0 and m["unique_sources"] == 8
comp = metrics.summarize_comparison([
    {"day": "2026-12-28", "first": [{"sports_fan": 8, "entertainment_fan": 7, "current_affairs_fan": 8}],
     "learned": [{"sports_fan": 5, "entertainment_fan": 6, "current_affairs_fan": 5}]}
])
assert comp["first"]["mean_off_target_per_puzzle"] == 5.0
assert comp["learned"]["mean_off_target_per_puzzle"] == 0.0
assert comp["delta"]["off_target_per_puzzle"] == -5.0

# Rule edit answer-leak check catches punctuation next to answer words
ans_word = sample["words"][0]["answer"]
learner.ask = lambda p, s: {"diagnosis": "d", "edits": [
    {"action": "add", "rule_id": "", "text": f'Avoid clues about "{ans_word}!" in news.', "evidence": [sample["words"][0]["id"]], "why": "w"}
]}
old_rules = [{"id": "v1-1", "text": "Keep clues crisp.", "results": []}]
r_after, notes, _ = learner.edit_rules(old_rules, sample, {w["id"]: f"{w['topic']}/article" for w in sample["words"]},
                                       learner.solve_rates([], base_mix), [], 2)
assert r_after == old_rules and notes == []

print("metrics & upgrade tests passed")
