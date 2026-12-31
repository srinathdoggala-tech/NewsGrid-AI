"""Run: python test_player.py (Gemini is faked, so no key or network needed)"""
import contextlib
import io
import json
import os
import re
import urllib.error

import gemini
import label
import player
from check_puzzle import LIMIT, check

puzzle = json.load(open("sample_puzzle.json", encoding="utf-8"))
ANSWERS = {w["id"]: w["answer"] for w in puzzle["words"]}
IDS = list(ANSWERS)
MEMORY = {p: {"notes": ["a note"], "headlines": ["a headline"]} for p in LIMIT}
prompts = []


def replies(*turns):
    queue = [[{"word": w, "guess": g} for w, g in turn] for turn in turns]
    prompts.clear()
    def mock_ask(prompt, schema):
        prompts.append(prompt)
        if queue:
            return queue.pop(0)
        # For retry calls or extra calls, return empty (no valid guess)
        return []
    player.ask = mock_ask


def right(ids):
    return [(i, ANSWERS[i]) for i in ids]


# Solves all 8: guesses are cleaned up, unknown ids and second tries are ignored, and there is no second call.
replies([("1D", " trailer ")] + [("99X", "HELLO"), ("1D", "AGAIN")] + right(IDS[1:]))
got = player.play(puzzle, "sports_fan", MEMORY["sports_fan"])
assert (got["words_solved"], got["gave_up"], len(got["attempts"]), len(prompts)) == (8, False, 8, 1)
assert not any(a in prompts[0] for a in ANSWERS.values()), "an answer leaked into the prompt"

# Each persona stops exactly at its own limit.
for persona, limit in LIMIT.items():
    replies([], [(i, "WRONG") for i in IDS])
    got = player.play(puzzle, persona, MEMORY[persona])
    assert (got["gave_up"], len(got["attempts"]), got["words_solved"]) == (True, limit, 0)

# Second look: only correct guesses add letters, tried words disappear, and skipped words count as misses.
replies(right(["1D"]) + [("2D", "WRONGS")], right(["3A"]))
got = player.play(puzzle, "current_affairs_fan", MEMORY["current_affairs_fan"])
assert "3A (5 letters) A _ _ _ _" in prompts[1] and "1D (" not in prompts[1] and "2D (" not in prompts[1]
assert (len(got["attempts"]), got["words_solved"], got["gave_up"]) == (8, 2, False)

# dubdub's checker accepts the plays.
plays = []
for persona in LIMIT:
    replies(right(IDS[:5]), [])
    plays.append(player.play(puzzle, persona, MEMORY[persona]))
assert check({**puzzle, "plays": plays}) == []

# Each persona reads full articles on its own topic only.
def take_notes(prompt, schema):
    prompts.append(prompt)
    return [{"article": int(n), "facts": [f"fact {n}"]} for n in re.findall(r"Article (\d+):", prompt)]


player.ask = take_notes
prompts.clear()
memory = player.read_news([{"topic": t, "title": f"T-{t}", "text": f"BODY-{t}"} for t in ("sports", "entertainment", "current_affairs", "other")])
assert [[t for t in ("sports", "entertainment", "current_affairs", "other") if f"BODY-{t}" in p] for p in prompts] == [["sports"], ["entertainment"], ["current_affairs"]]
assert len(memory["sports_fan"]["headlines"]) == 4 and memory["sports_fan"]["notes"] == ["fact 0"]

# An article Gemini skipped is read again, and only that one.
player.ask = lambda prompt, schema: take_notes(prompt, schema)[-1:]
prompts.clear()
memory = player.read_news([{"topic": t, "title": "T", "text": "B"} for t in ("sports", "sports", "entertainment", "current_affairs")])
assert memory["sports_fan"]["notes"] == ["fact 0", "fact 1"] and len(prompts) == 4 and "Article 1:" not in prompts[1]

# Labelling fixes topics and drops repeats.
label.ask = lambda prompt, schema: [dict(n=0, topic="current_affairs", same_story_as=0), dict(n=1, topic="sports", same_story_as=0)]
article = {"topic": "sports", "title": "Rupee falls", "text": "x", "url": "https://e.com/a"}
assert [a["topic"] for a in label.label([article, article])] == ["current_affairs"]

# The key never appears in the URL, the output or an error, and the call limit holds.
os.environ["GEMINI_API_KEY"] = "secret-test-key"
gemini.time.sleep = lambda s: None
seen = []


def refuse(request, timeout):
    seen.append(request)
    raise urllib.error.HTTPError(request.full_url, code, "no", {}, io.BytesIO(b"bad key secret-test-key"))


gemini.urllib.request.urlopen = refuse
for code, calls in ((400, 1), (503, 4)):
    before, out = len(seen), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            gemini.ask("hi", {})
        raise AssertionError("should have stopped")
    except SystemExit as error:
        assert "secret" not in str(error) + out.getvalue(), "key leaked"
        assert error.__suppress_context__ or "***" in str(error)
    assert len(seen) - before == calls
assert all("secret" not in r.full_url for r in seen)
gemini.used["calls"] = gemini.MAX_CALLS
try:
    gemini.ask("hi", {})
    raise AssertionError("limit ignored")
except SystemExit as error:
    assert "limit" in str(error)
assert len(seen) == 5
print("player tests passed")
