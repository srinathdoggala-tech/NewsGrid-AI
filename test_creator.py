"""Run: python test_creator.py (Gemini is faked, so no key or network needed)"""
import json
from collections import Counter

import creator
from check_puzzle import LIMIT, check

strategy = json.load(open("strategy.json", encoding="utf-8"))
assert sum(strategy["mix"].values()) == 8 and set(strategy["mix"]) == {f"{t}/{p}" for t in creator.TOPICS for p in ("headline", "article")}

WORDS = """STADIUM TENNIS CRICKET MEDAL TROPHY LEAGUE COACH RUNNER SINGER ACTOR TRAILER ALBUM CINEMA DANCER CONCERT DRAMA
MINISTER TREATY SENATE BUDGET TARIFF ROCKET MARKET ELECTION""".split()
articles = [{"topic": creator.TOPICS[n // 8], "title": f"{w.title()} story" if n % 2 else f"Item {n}",
             "text": f"People spoke about the {w.lower()} today.", "url": f"https://e.com/{n}", "published_date": "2026-12-30"}
            for n, w in enumerate(WORDS)]


def entry(n, **changes):
    return {"article": n, "answer": WORDS[n].lower(), "clue": f"Hint {n}", "quote": articles[n]["text"], **changes}


extra, rejected, prompts = [], [], []


def fake(prompt, schema):
    prompts.append(prompt)
    if schema is creator.BAD:
        return [{"n": n, "problem": "x"} for n in rejected]
    return extra + [entry(n) for n in range(24) if f"Article {n}:" in prompt]


creator.ask = fake

# A full puzzle: exact mix, right kinds, and dubdub's checker accepts it (plays are empty give-ups here).
puzzle, kinds = creator.create(articles, strategy, "test-1")
assert Counter(kinds.values()) == Counter(strategy["mix"]) and len(prompts) == 4
plays = [{"persona": p, "attempts": [], "gave_up": False, "words_solved": 0} for p in LIMIT]
assert check({**puzzle, "plays": plays}) == []

# Learned rules reach the prompt.
prompts.clear()
creator.create(articles, {**strategy, "rules": [{"id": "r1", "text": "Prefer places."}]}, "test-2")
assert "- Prefer places." in prompts[0]

# Code rejects what it can't prove or what leaks, whatever Gemini says.
good = entry(0)
for change in ({"clue": "Where the stadiums are"}, {"clue": "A sta dium"}, {"clue": "First name of a hero"}, {"quote": "The stadium was sold."}, {"answer": "arena"},
               {"article": 99}, {"article": 9}, {"answer": "the stadium"}):
    extra[:] = [{**good, "clue": "Bad entry", **change}]
    found = creator._candidates(articles, [], set())
    assert found["STADIUM"]["clue"] == good["clue"] and set(found) == set(WORDS), change
extra.clear()
assert creator._leaks("AIRLINES", "Low-cost airline group") and not creator._leaks("SERIES", "India beat England in this")

# The editor's rejections are dropped, and one story gives at most two answers.
rejected[:] = [0]
assert "STADIUM" not in creator._reviewed(creator._candidates(articles, [], set()))
rejected.clear()
same = {w: {"clue": "c", "quote": "q", "article": articles[0]} for w in "ABC"}
assert list(creator._reviewed(same)) == ["A", "B"]

# If a kind runs short, it asks once more, then changes one word's kind instead of crashing.
short = {**strategy, "mix": {**strategy["mix"], "sports/headline": 5, "sports/article": 0, "entertainment/article": 0}}
prompts.clear()
puzzle, kinds = creator.create(articles, short, "test-3")
assert len(prompts) >= 7 and len(kinds) == 8 and "Already used" in prompts[4]
print("creator tests passed")
