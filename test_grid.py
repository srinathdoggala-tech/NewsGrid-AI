"""Run: python test_grid.py"""
import random
import time
from collections import Counter

from check_puzzle import check
from grid import build

POOL = """WICKET MEDAL BUDGET MERGER ACTOR SINGER TRAILER ALBUM GUKESH KOHLI CHESS TROPHY CAPTAIN STADIUM FINAL SERIES
COACH BOWLER SEQUEL DIRECTOR OSCAR NETFLIX CONCERT BIOPIC RAILWAY TARIFF RUPEE ELECTION SENATE MINISTER BILL COURT
STRIKE CHIP ROCKET ISRO SEBI TATA GOLD VISA TREATY DRONE STORM IPL GOA RBI KERALA MUMBAI DELHI PUNJAB""".split()


def errors(puzzle):
    words = [{**w, "clue": "?", "topic": "other", "source": {"url": "http://x", "published_date": "2026-12-30"}} for w in puzzle["words"]]
    plays = [{"persona": p, "attempts": [], "gave_up": False, "words_solved": 0} for p in ("sports_fan", "entertainment_fan", "current_affairs_fan")]
    return check({"puzzle_id": "t", "news_date": "2026-12-30", "grid": puzzle["grid"], "words": words, "plays": plays})


def crossings(puzzle):
    return sum(len(w["answer"]) for w in puzzle["words"]) - sum(ch != "#" for row in puzzle["grid"] for ch in row)


NEED = {"sports": 3, "entertainment": 2, "current_affairs": 3}
for size in (12, 18, 24):
    rng, puzzles, start = random.Random(size), [], time.time()
    for seed in range(50):
        pool = {a: list(NEED)[i % 3] for i, a in enumerate(rng.sample(POOL, size))}
        puzzle = build(pool, NEED, seed)
        if puzzle:
            assert Counter(pool[w["answer"]] for w in puzzle["words"]) == NEED
            assert errors(puzzle) == [], (pool, errors(puzzle))
            puzzles.append(puzzle)
    print(f"pool of {size}: {len(puzzles)}/50 fitted, {sum(map(crossings, puzzles)) / max(1, len(puzzles)):.1f} crossings, {(time.time() - start) * 20:.0f} ms each")
assert len(puzzles) == 50, "a pool of 24 should always fit"

assert build(pool, NEED, 5) == build(pool, NEED, 5), "same seed must give the same grid"
assert build(dict.fromkeys(["AAA", "BBB", "CCC", "DDD", "EEE", "FFF", "GGG", "HHH"], "x"), {"x": 8}) is None
assert build(pool, {"unknown kind": 8}) is None
for bad_pool, bad_need in ((pool, {"sports": 7}), ({**pool, "NEW DELHI": "sports"}, NEED), ({**pool, "PARLIAMENT": "sports"}, NEED)):
    try:
        build(bad_pool, bad_need)
    except ValueError:
        continue
    raise AssertionError(f"accepted {bad_need}")
print("grid tests passed")
