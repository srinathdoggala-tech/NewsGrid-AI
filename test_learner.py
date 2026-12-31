"""Run: python test_learner.py (Gemini and the news are faked, so no key or network needed)"""
import contextlib
import io
import json
import tempfile
from pathlib import Path
from xml.etree import ElementTree

import learner
import run
from check_puzzle import LIMIT

sample = json.load(open("sample_puzzle.json", encoding="utf-8"))
first = json.load(open("strategy.json", encoding="utf-8"))
MIX, IDS = first["mix"], [w["id"] for w in sample["words"]]
KINDS = {w["id"]: f"{w['topic'] if w['topic'] in learner.FAVOURITE.values() else 'sports'}/article" for w in sample["words"]}


def puzzle_with(solved):
    """The sample puzzle, played so each persona solves that many words (0 to 8) and then stops or gives up."""
    answers, plays = {w["id"]: w["answer"] for w in sample["words"]}, []
    for persona, n in zip(LIMIT, solved):
        misses = min(8 - n, LIMIT[persona])
        plays.append({"persona": persona, "gave_up": misses == LIMIT[persona], "words_solved": n, "attempts":
                      [{"word": i, "guess": answers[i]} for i in IDS[:n]] + [{"word": i, "guess": ""} for i in IDS[n:n + misses]]})
    return {**sample, "plays": plays}


# Distance from the target, and evidence that ignores words never reached.
assert [learner.off_target(puzzle_with(s)["plays"]) for s in ((5, 6, 5), (8, 4, 6), (0, 0, 0))] == [0, 3, 15]
assert len(learner.observe(puzzle_with((0, 0, 0)), KINDS)) == 3 + 4 + 6

# The give-up maths, checked by hand.
near = lambda a, b: abs(a - b) < 1e-9
assert near(learner.expected_off_target([1] * 8, 3), 2) and near(learner.expected_off_target([0] * 8, 3), 5)
assert near(learner.expected_off_target([1] * 5 + [0] * 3, 3), 0) and near(learner.expected_off_target([1] * 4 + [0.5] + [0] * 3, 3), 0.5)

# Evidence moves the rates, newer evidence counts more, and similar kinds inform each other.
rates = learner.solve_rates([], MIX)
assert set(rates.values()) == {0.5}
miss, hit = [["sports_fan", "entertainment/article", False]], [["sports_fan", "entertainment/article", True]]
assert learner.solve_rates([miss, hit], MIX)["sports_fan", "entertainment/article"] > 0.5
rates = learner.solve_rates([miss * 4], MIX)
assert rates["sports_fan", "entertainment/article"] < rates["sports_fan", "current_affairs/article"] < 0.5 == rates["sports_fan", "sports/article"]

# The mix moves the right way, within its limits.
sharp = [[p, k, "headline" in k or k.startswith(t)] for p, t in learner.FAVOURITE.items() for k in MIX] * 5
new = learner.best_mix(MIX, [sharp])
assert sum(new.values()) == 8 and sum(abs(new[k] - MIX[k]) for k in MIX) <= 2 * learner.MAX_MOVES
assert sum(n for k, n in new.items() if "headline" in k) > 3

# Rule edits: good ones land, and code refuses ones without evidence, about this puzzle, or unknown.
answer = sample["words"][0]["answer"].title()


def edits(*rows):
    learner.ask = lambda prompt, schema: {"diagnosis": "d", "edits": [
        dict(zip(("action", "rule_id", "text", "evidence", "why"), r)) for r in rows]}


old = [{"id": "v1-1", "text": "Mention the place in the clue.", "results": [3]}]
args = (puzzle_with((8, 8, 8)), KINDS, rates, [], 2)
edits(("add", "", "Leave out dates and numbers.", [IDS[0]], "w"), ("remove", "v1-1", "", [IDS[1]], "w"))
rules, notes, _ = learner.edit_rules(old, *args)
assert [r["id"] for r in rules] == ["v2-1"] and len(notes) == 2 and len(old) == 1
for bad in (("add", "", "Leave out dates.", [], "w"), ("add", "", "Leave out dates.", ["99Z"], "w"), ("edit", "nope", "Leave out dates.", [IDS[0]], "w"),
            ("add", "", f"Never mention {answer}.", [IDS[0]], "w"), ("add", "", "x" * 300, [IDS[0]], "w")):
    edits(bad)
    assert learner.edit_rules(old, *args)[:2] == (old, []), bad

# The loop: keeps a better change, undoes a worse one, leaves a good puzzle alone, and survives a crash.
run.OUT = Path(tempfile.mkdtemp()) / "results"
run.load_day, run.read_news = lambda day: [day], lambda articles: {}
used, crash_on = [], None


def create(articles, strategy, puzzle_id):
    if puzzle_id == crash_on:
        raise RuntimeError("crash")
    used.append((puzzle_id, strategy["version"]))
    return {**sample, "puzzle_id": puzzle_id}, KINDS


SCORES = {"round-1": (8, 8, 8), "practice-1": (7, 6, 6), "round-2": (7, 6, 6), "practice-2": (3, 3, 3), "round-3": (5, 5, 6)}
run.create = create
run.play_all = lambda puzzle, memory: puzzle_with(SCORES.get(puzzle["puzzle_id"], (5, 5, 5)))["plays"]
edits(("add", "", "Leave out dates and numbers.", [IDS[0]], "w"))
days, quiet = ["2026-12-01", "2026-12-02", "2026-12-03"], io.StringIO()
with contextlib.redirect_stdout(quiet):
    crash_on = "round-2"
    try:
        run.learn(days)
        raise AssertionError("should have crashed")
    except RuntimeError:
        crash_on = None
    run.learn(days)
assert used == [("round-1", 0), ("practice-1", 1), ("round-2", 1), ("practice-2", 2), ("round-3", 1)]
log = (run.OUT / "improvement_log.md").read_text(encoding="utf-8")
assert [log.count(x) for x in ("## Round", "Kept:", "Undone:", "nothing was changed")] == [3, 1, 1, 1]
state = run.load(run.OUT / "state.json")
assert len(state["evidence"]) == 5 and state["strategy"]["rules"][0]["results"] == [1, 1, 0]
assert run.load(run.OUT / "strategy-0.json") == first

# Finals: refuses learning days, saves the first play, and compares both strategies on the same days.
with contextlib.redirect_stdout(quiet):
    try:
        run.final(days[:1])
        raise AssertionError("used a learning day")
    except SystemExit:
        pass
    run.final(["2026-12-04", "2026-12-05"])
    used.clear()
    run.final(["2026-12-04", "2026-12-05"])
assert not used and run.load(run.OUT / "final-2.json")["puzzle_id"] == "final-2"
assert "| learned | sports_fan | 5, 5, 5 / 5, 5, 5 | 5.0 | 6 of 6 |" in (run.OUT / "comparison.md").read_text(encoding="utf-8")

# Charts: every chart is valid SVG with the right number of marks, and the page has one row per round.
marks = {n: len(list(ElementTree.parse(run.OUT / f"{n}.svg").iter("{http://www.w3.org/2000/svg}circle"))) for n in ("solved", "off_target", "comparison")}
assert marks == {"solved": 9, "off_target": 0, "comparison": 36}
page = (run.OUT / "progress.md").read_text(encoding="utf-8")
assert "| 1 | 2026-" in page and "| 3 | 2026-" in page and page.count("Kept:") == page.count("Undone:") == 1
print("learner tests passed")
