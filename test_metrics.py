"""Run: python test_metrics.py (offline tests for metrics, taste/generic/partial filters, constraints, CI, RSS fallback, and sensitivity)"""
import json

import creator
import grid
import learner
import metrics
import news
import player

# Morphological and stem leak checks
assert creator._leaks("MERGER", "Two rival banks merging")
assert creator._leaks("SINGER", "Pop star singing at stadium")
assert creator._leaks("AIRLINES", "Low-cost airline group")
assert creator._leaks("TRAILER", "A tra iler drops")
assert not creator._leaks("ACTOR", "Performer making his directing debut")
assert not creator._leaks("SERIES", "India beat England in this")
assert not creator._leaks("WICKET", "It fell on the last ball to seal a one-run win")

# Taste filter checks clue, quote, title, and answer (catches "drugged" and "sexual assault" in title)
assert creator._is_poor_taste("CRICKETER", "Ex-player investigated over alleged pub incident involving drugged beverages", "", "")
assert creator._is_poor_taste("STAR", "Harmless clue", "safe quote", "Former player accused of sexual assault and spiking drinks")
assert not creator._is_poor_taste("CARLSEN", "Chess champion wins World Blitz title", "Magnus Carlsen claims title", "World Blitz news")

# Partial proper nouns: block incomplete halves, allow complete countries
assert creator._is_partial_proper_noun("LANKA")
assert creator._is_partial_proper_noun("CZECH")
assert not creator._is_partial_proper_noun("YEMEN")
assert not creator._is_partial_proper_noun("OMAN")

# Generic answers and clue normalization
assert creator._is_generic_answer("ARMY") and creator._is_generic_answer("COMPLAINT") and creator._is_generic_answer("CRICKETER")
assert not creator._is_generic_answer("HASINA") and not creator._is_generic_answer("ANTHROPIC")
assert creator._normalize_clue("  two-minute preview. ") == "Two-minute preview"

# Own-headline classification: only True when in that article's own title
arts = [
    {"topic": "sports", "title": "Dhoni speaks on gaming", "text": "Dhoni praised young players in India.", "url": "https://e.com/1", "published_date": "2026-12-30"},
    {"topic": "sports", "title": "Cricket match update", "text": "India won the cricket series in Melbourne.", "url": "https://e.com/2", "published_date": "2026-12-30"},
]
orig_ask = creator.ask
creator.ask = lambda p, s, **kw: [
    {"article": 0, "answer": "DHONI", "clue": "Former India skipper backs gaming", "quote": "Dhoni praised young players in India."},
    {"article": 1, "answer": "INDIA", "clue": "Country winning Melbourne series", "quote": "India won the cricket series in Melbourne."},
]
found = creator._candidates(arts, [], set(), avoid_answers=set())
creator.ask = orig_ask
assert found["DHONI"]["kind"] == "sports/headline" and found["DHONI"]["in_own_headline"] is True
# "INDIA" is in body of art 1, not in art 1's own title ("Cricket match update")
assert found["INDIA"]["kind"] == "sports/article" and found["INDIA"]["in_own_headline"] is False

# JSON-LD article extraction + UTC & IST date normalization + meta fallback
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
head, body, pub = news.extract_jsonld_article(html_doc, tz=news.timezone.utc)
assert head == "India wins thrilling Test match" and pub == "2026-12-30" and "Melbourne" in body

html_utc_shift = '<script type="application/ld+json">{"@type":"NewsArticle","datePublished":"2026-12-30T01:00:00+05:30","articleBody":"The team played well in the game and the fans loved the win."}</script>'
assert news.extract_jsonld_article(html_utc_shift, tz=news.timezone.utc)[2] == "2026-12-29"
assert news.extract_jsonld_article(html_utc_shift, tz=news.IST)[2] == "2026-12-30"

meta_html = '<meta property="article:published_time" content="2026-12-30T10:00:00+00:00"><p>' + ("The team won the final match comfortably in front of fans. " * 20) + '</p>'
_, mbody, mdate = news.extract_meta_fallback(meta_html, tz=news.timezone.utc)
assert mdate == "2026-12-30" and mbody and len(mbody) > news.MIN_CHARS

# RSS feed item filtering by exact UTC date
rss_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
<item><title>Right day</title><link>https://example.com/a</link><pubDate>Wed, 30 Dec 2026 10:00:00 +0000</pubDate></item>
<item><title>Wrong day</title><link>https://example.com/b</link><pubDate>Tue, 29 Dec 2026 23:00:00 +0000</pubDate></item>
<item><title>IST right UTC wrong</title><link>https://example.com/c</link><pubDate>Wed, 30 Dec 2026 02:00:00 +0530</pubDate></item>
</channel></rss>"""
assert [i["title"] for i in news._parse_feed_items(rss_xml, "sports", "Test", "2026-12-30", tz=news.timezone.utc)] == ["Right day"]

# Backtracking fallback builds a valid grid for a tight pool
tight2 = {"WICKET": "s", "MEDAL": "s", "CRICKET": "s", "BUDGET": "c", "MERGER": "c", "ACTOR": "e", "SINGER": "e", "TRAILER": "e"}
built = grid.build(tight2, {"s": 3, "c": 2, "e": 3}, seed=0, tries=0, use_backtrack=True)
assert built is not None and len(built["words"]) == 8

# Brier calibration + crossing_bonus + sensitivity_analysis + diagnosis summary
ev = [["sports_fan", "sports/headline", True], ["sports_fan", "entertainment/article", False]]
assert abs(learner.brier_score(ev, {("sports_fan", "sports/headline"): 1.0, ("sports_fan", "entertainment/article"): 0.0})) < 1e-9
assert learner.expected_off_target([0.5] * 8, 3, crossing_bonus=0.10) != learner.expected_off_target([0.5] * 8, 3, crossing_bonus=0.0)
base_mix = json.load(open("strategy.json", encoding="utf-8"))["mix"]
sens = learner.sensitivity_analysis([ev * 4], base_mix)
assert set(sens) == {"fade", "lean", "move_penalty", "crossing_bonus"}

# Best mix allows count=4 for a single kind within topic bounds 2..4
skewed = [["sports_fan", "sports/headline", True], ["entertainment_fan", "sports/headline", True],
          ["current_affairs_fan", "sports/headline", True], ["sports_fan", "sports/article", False],
          ["entertainment_fan", "sports/article", False], ["current_affairs_fan", "sports/article", False]] * 8
moved = learner.best_mix(base_mix, [skewed])
assert sum(moved.values()) == 8 and moved["sports/headline"] >= base_mix["sports/headline"]

# Puzzle metrics: crossing violation & wrong-length detection + cross_day_repeats + paired bootstrap CI
sample = json.load(open("sample_puzzle.json", encoding="utf-8"))
m = metrics.puzzle_metrics(sample)
assert m["off_target"] == 0 and m["target_hits"] == 3 and m["crossing_violations"] == 0 and m["wrong_length_guesses"] == 0
bad_sample = json.loads(json.dumps(sample))
bad_sample["plays"][0]["attempts"][5]["guess"] = "WRONGX"  # 6 letters for 8A (SINGER, 6)
bad_sample["plays"][0]["attempts"][6]["guess"] = "BAD"     # 3 letters for 4D (BUDGET, 6) -> len err
m_bad = metrics.puzzle_metrics(bad_sample)
assert m_bad["wrong_length_guesses"] == 1
assert metrics.cross_day_repeats([sample, sample])["TRAILER"] == ["final-1", "final-1"]
sig = metrics.paired_bootstrap_ci([-2, -1, -2, -1, -2])
assert sig["mean_diff"] < 0 and sig["ci95_high"] < 0 and sig["permutation_p"] < 0.1

# Diagnosis summary counts wrong_guesses (excluding correct guesses!) and blank_misses
summary = learner._diagnosis_summary(sample)
assert "wrong_guesses=0" in summary and "blank_misses=3" in summary

# Rule edit answer-leak check catches punctuation next to answer words
import gemini

ans_word = sample["words"][0]["answer"]
orig_learner_ask = learner.ask
learner.ask = lambda p, s: {"diagnosis": "d", "edits": [
    {"action": "add", "rule_id": "", "text": f'Avoid clues about "{ans_word}!" in news.', "evidence": [sample["words"][0]["id"]], "why": "w"}
]}
old_rules = [{"id": "v1-1", "text": "Keep clues crisp.", "results": []}]
try:
    r_after, notes, _ = learner.edit_rules(old_rules, sample, {w["id"]: f"{w['topic']}/article" for w in sample["words"]},
                                           learner.solve_rates([], base_mix), [], 2)
finally:
    learner.ask = orig_learner_ask
assert r_after == old_rules and notes == []

# Day-level cluster summary in summarize_comparison + default model alignment
comp_sample = [
    {"day": "2026-12-28", "first": [{"sports_fan": 6, "entertainment_fan": 6, "current_affairs_fan": 7}],
     "learned": [{"sports_fan": 6, "entertainment_fan": 6, "current_affairs_fan": 6}]},
    {"day": "2026-12-29", "first": [{"sports_fan": 8, "entertainment_fan": 7, "current_affairs_fan": 5}],
     "learned": [{"sports_fan": 7, "entertainment_fan": 7, "current_affairs_fan": 6}]},
]
cs = metrics.summarize_comparison(comp_sample)
assert cs["day_level"]["n_days"] == 2 and cs["day_level"]["by_day"][0]["diff"] == -1.0 and cs["day_level"]["mean_day_diff"] == -1.0
assert gemini.DEFAULT_MODEL == "gemini-3.1-flash-lite"

# Player hard-constraint check rejects wrong length and crossing mismatch cleanly
p_word = sample["words"][0]  # 1D TRAILER
assert player._constraint_error(p_word, "TRAIL", {}) is not None
assert player._constraint_error(p_word, "XRAILER", {(1, 1): "T"}) is not None
assert player._constraint_error(p_word, "TRAILER", {(1, 1): "T"}) is None

# Hardened creator filters: alt-name leak, initialisms/acronyms, death/bereavement, LAZY family name, generic filler, headline copy
assert creator._leaks_alt_name("KANGANA", "Ranaut who made the iconic nepotism remark", "Karan Johar had the option to remove Kangana Ranaut’s ‘nepotism’ remark")
assert creator._leaks_alt_name("VIRAT", "Kohli whose spiritual side was recalled by the host", "‘Virat Kohli has a spiritual side to him’")
assert not creator._leaks_alt_name("CHOPRA", "Former Indian cricketer who debated Pant's approach", "Aakash Chopra on Rishabh Pant’s approach")
assert creator._is_abbreviation("KNZM", "Kane Williamson thought knighthood mail was spam", "New Zealand Order of Merit KNZM")
assert creator._is_abbreviation("NPCI", "NPCI defers cap", "Payments app granted extension by NPCI")
assert not creator._is_abbreviation("PHONEPE", "PhonePe gets more time", "PhonePe, Google Pay get more time")
assert not creator._is_abbreviation("MYTH", "A myth busted", "It is a myth in sports")
assert creator._is_poor_taste("MAHHI", "Television performer", "", "Mahhi Vij’s father Vinod Vij dies; ex-husband offers support")
assert not creator._is_poor_taste("ACTOR", "Performer who shot a film in Pune", "He played a great shot in the scene", "Actor talks cinema")
assert creator.LAZY.search("Family name of the background musician")
assert creator.LAZY.search("Nickname of the opener")
assert creator._is_generic_answer("NOISE")
assert creator._too_much_headline_copy("Director Jake helming the movie Jumanji: Open World", "‘Jumanji: Open World’ movie review: CGI dice")
assert not creator._too_much_headline_copy("Former Australian captain urged not to end Test career", "Ahead of BGT in India, Australia coach urges Steve Smith to not end Test career")
assert "error_details" in gemini.used and "retried" in gemini.used["error_details"]

# Clean up any leftover answer_history pollution from prior runs only in test assertions
print("metrics & upgrade tests passed")
