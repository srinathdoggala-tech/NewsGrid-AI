"""Run: python test_run_e2e.py (fully mocked offline e2e test for run.py, ambiguity check, defaults, and byte caps)"""
import contextlib
import io
import json
import tempfile
import urllib.request
from datetime import date
from pathlib import Path

import creator
import gemini
import label
import learner
import news
import run
from check_puzzle import LIMIT, check

sample = json.load(open("sample_puzzle.json", encoding="utf-8"))
first = json.load(open("strategy.json", encoding="utf-8"))
KINDS = {
    w["id"]: f"{w['topic'] if w['topic'] in learner.FAVOURITE.values() else 'sports'}/article"
    for w in sample["words"]
}
IDS = [w["id"] for w in sample["words"]]

# 1. Rolling default dates: 5 learning + 3 disjoint final days ending yesterday
l_days, f_days = run.default_days(today=date(2027, 1, 2))
assert l_days == ["2026-12-25", "2026-12-26", "2026-12-27", "2026-12-28", "2026-12-29"], l_days
assert f_days == ["2026-12-30", "2026-12-31", "2027-01-01"], f_days
assert not (set(l_days) & set(f_days))

# 2. Blind ambiguity gate rejects entries with an equally valid alternative of exact same length
kept = {
    "ROHIT": {"clue": "Indian opener involved in rumor", "article": {"title": "Rohit and Virat talk"}},
    "ANAND": {"clue": "Indian chess legend in Kolkata", "article": {"title": "Anand headlines Kolkata event"}},
}
orig_creator_ask = creator.ask
try:
    creator.ask = lambda p, s, **kw: [
        {"n": 0, "alt_answers": ["VIRAT"]},  # same length (5) and != ROHIT -> reject
        {"n": 1, "alt_answers": ["GUKESH"]},  # different length (6 != 5) -> keep
    ]
    st = {}
    filtered = creator._ambiguity_check(kept, stats=st, enabled=True)
    assert list(filtered) == ["ANAND"] and st["ambiguity_rejected"] == 1
finally:
    creator.ask = orig_creator_ask

# 3. Module-level gemini.ask indirection works for label.py and learner.py
orig_g_ask = gemini.ask
try:
    gemini.ask = lambda p, s, **kw: [{"n": 0, "topic": "sports", "same_story_as": 0}]
    assert label.ask("p", {})[0]["topic"] == "sports"
    gemini.ask = lambda p, s, **kw: {"diagnosis": "ok", "edits": []}
    assert learner.ask("p", {})["diagnosis"] == "ok"
finally:
    gemini.ask = orig_g_ask

# 4. Response byte caps reject oversized responses in news.py and gemini.py
class _BigResp:
    def __init__(self, size):
        self._size = size
    def read(self, n=-1):
        return b"x" * (self._size if n < 0 else min(self._size, n))
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False

orig_news_open = news.urllib.request.urlopen
orig_gem_open = gemini.urllib.request.urlopen
orig_key = news.os.environ.get("GEMINI_API_KEY")
try:
    news.urllib.request.urlopen = lambda req, timeout=15: _BigResp(news.MAX_RESPONSE_BYTES + 10)
    try:
        news._fetch_url("https://example.com", timeout=5, retries=1)
        raise AssertionError("news byte cap failed")
    except ValueError:
        pass
    news.os.environ["GEMINI_API_KEY"] = "test-cap-key"
    gemini.urllib.request.urlopen = lambda req, timeout=15: _BigResp(gemini.MAX_RESPONSE_BYTES + 10)
    try:
        gemini._post({"contents": []})
        raise AssertionError("gemini byte cap failed")
    except ValueError:
        pass
finally:
    news.urllib.request.urlopen = orig_news_open
    gemini.urllib.request.urlopen = orig_gem_open
    if orig_key is None:
        news.os.environ.pop("GEMINI_API_KEY", None)
    else:
        news.os.environ["GEMINI_API_KEY"] = orig_key

# 5. End-to-end mocked learn -> final -> ablate pipeline with avoidance propagation and day_level metrics
def _puzzle_for(puzzle_id, day):
    p = json.loads(json.dumps(sample))
    p["puzzle_id"] = puzzle_id
    p["news_date"] = day
    for w in p["words"]:
        w["source"]["published_date"] = day
    return p

def _play_scores(puzzle, target_tuple):
    answers, plays = {w["id"]: w["answer"] for w in puzzle["words"]}, []
    for persona, n in zip(LIMIT, target_tuple):
        misses = min(8 - n, LIMIT[persona])
        plays.append({
            "persona": persona,
            "gave_up": misses == LIMIT[persona],
            "words_solved": n,
            "attempts": [{"word": i, "guess": answers[i]} for i in IDS[:n]]
                        + [{"word": i, "guess": ""} for i in IDS[n:n + misses]],
        })
    return plays

seen_avoids = []
orig_out, orig_load, orig_read, orig_create, orig_play = run.OUT, run.load_day, run.read_news, run.create, run.play_all
orig_learner_ask = learner.ask
try:
    run.OUT = Path(tempfile.mkdtemp()) / "results"
    run.load_day = lambda d: [{"published_date": d, "topic": "sports", "title": "t", "text": "x", "url": "https://e.com"}]
    run.read_news = lambda arts: {}

    def fake_create(articles, strategy, puzzle_id):
        seen_avoids.append((puzzle_id, set(creator.AVOID_ANSWERS)))
        return _puzzle_for(puzzle_id, articles[0]["published_date"]), KINDS

    run.create = fake_create
    run.play_all = lambda puz, mem: _play_scores(puz, (7, 6, 6) if puz["puzzle_id"].startswith("round-") else (6, 6, 5))
    learner.ask = lambda p, s: {"diagnosis": "d", "edits": [
        {"action": "add", "rule_id": "", "text": "Keep clues specific and unambiguous.", "evidence": [IDS[0]], "why": "w"}
    ]}

    with contextlib.redirect_stdout(io.StringIO()):
        run.learn(l_days)
        run.final(f_days)
        run.ablate(f_days)

    # final() and ablate() must receive training answers in AVOID_ANSWERS
    train_words = {w["answer"] for w in sample["words"]}
    final_avoids = {pid: av for pid, av in seen_avoids if pid == "final-1" or pid == "mix_only-1"}
    assert train_words <= final_avoids["final-1"]
    assert train_words <= final_avoids["mix_only-1"]

    # metrics.json and comparison.md must include day_level stats
    m = run.load(run.OUT / "metrics.json")
    assert m["final_comparison"]["day_level"]["n_days"] == 3
    comp_md = (run.OUT / "comparison.md").read_text(encoding="utf-8")
    assert "Day-level mean off-target" in comp_md and "2027-01-01" in comp_md

    # ablation.json & ablation.md must contain all 4 arms and valid JSON puzzles
    ab = run.load(run.OUT / "ablation.json")
    assert set(ab["summary"]) == {"first", "mix_only", "rules_only", "learned"}
    for name in ("final-1", "final-2", "final-3", "baseline-1", "baseline-2", "baseline-3", "mix_only-1", "rules_only-1"):
        puz = run.load(run.OUT / f"{name}.json")
        assert check(puz) == [], f"{name} failed check: {check(puz)}"
finally:
    run.OUT, run.load_day, run.read_news, run.create, run.play_all = orig_out, orig_load, orig_read, orig_create, orig_play
    learner.ask = orig_learner_ask

print("run_e2e tests passed")
