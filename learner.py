"""The learner: reads how the personas played and proposes the creator's next strategy.

The word mix is chosen by maths (empirical Bayes solve rates + exact give-up DP), because it is counting.
The clue rules are edited by Gemini, because they are language — then validated by code against evidence.
"""
import re
from copy import deepcopy
from itertools import product

import gemini
from check_puzzle import LIMIT
from gemini import ask
from player import FAVOURITE

LOW, HIGH = 5, 6      # the target: each persona solves 5 or 6 of 8
FADE = 0.8            # each newer puzzle makes older evidence count a little less, since clue rules evolve
LEAN = 3              # hierarchical prior weight on results for similar kinds of word
MAX_MOVES = 2         # words that may change kind per round, so one odd puzzle can't swing the strategy
MAX_EDITS, MAX_RULES = 2, 8

EDITS = {"type": "object", "required": ["diagnosis", "edits"], "properties": {
    "diagnosis": {"type": "string"},
    "edits": {"type": "array", "items": {"type": "object", "required": ["action", "rule_id", "text", "evidence", "why"], "properties": {
        "action": {"type": "string", "enum": ["add", "edit", "remove"]}, "rule_id": {"type": "string"},
        "text": {"type": "string"}, "evidence": {"type": "array", "items": {"type": "string"}}, "why": {"type": "string"}}}}}}

REFLECT = """You coach the writer of a daily news crossword. Three readers played its latest puzzle. Each should solve 5 or 6 of
the 8 words: fewer is frustrating, more is boring. Improve the clue-writing rules so the next puzzles, about other news,
land there.

The readers: sports_fan, entertainment_fan and current_affairs_fan. Each read full articles on their own topic and only
the headlines of everything else. They stop after 3, 4 and 6 misses in a row. A "headline" answer is in one of the
day's headlines; an "article" answer is only in the full text.

Scores: {scores}

Diagnosis summary:
{summary}

Words, and what each reader did:
{words}

How often each reader solves each kind of word, estimated from every puzzle so far:
{rates}

Current rules (with how far off target, in total, each puzzle made under them was; 0 is perfect):
{rules}

Earlier changes and what happened:
{history}

The number of words of each kind is handled separately, so don't write rules about that. Propose at most 2 edits:
"add" a rule (rule_id ""), "edit" a rule's text, or "remove" a rule that isn't helping (text ""). For each, list the word
ids that show the need, and why. A good rule is one sentence, says what to do in the clue, works on any day's news, and
names no person, place or story from this puzzle. If the scores are too high, clues should give away less; if too low,
more; if the readers differ, say which topic's clues to change. Every clue must stay fair and fun. Make one harder by
relying on what happened in the story, so a reader who followed it still gets it, and never by being vague or obscure or
by asking about a side detail. Scores are steadiest when each word is clearly within a reader's reach or clearly out of it.
Words that are a coin-flip make scores swing by luck, so sharpen them one way or the other. Propose nothing if the clues
weren't the problem. Start with a one-sentence diagnosis."""


def _plain_tokens(text):
    return set(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def scores(plays):
    return {p["persona"]: p["words_solved"] for p in plays}


def off_target(plays):
    """Total words the three personas are away from 5-6. 0 is perfect."""
    return sum(max(LOW - s, s - HIGH, 0) for s in scores(plays).values())


def observe(puzzle, kinds):
    """One puzzle's evidence: [persona, kind, solved] per word tried. Words never reached say nothing about difficulty."""
    answers = {w["id"]: w["answer"] for w in puzzle["words"]}
    return [[p["persona"], kinds[a["word"]], a["guess"] == answers[a["word"]]] for p in puzzle["plays"] for a in p["attempts"]]


def solve_rates(evidence, kinds):
    """Each persona's chance of solving each kind of word using faded hierarchical empirical Bayes.

    Five rounds give only a few tries per kind, so each estimate leans on the persona's results for similar kinds
    (e.g., article words from both topics they don't follow), and that in turn starts from Beta(1, 1) = 50/50.
    """
    def similar(persona, kind):
        topic, place = kind.split("/")
        return persona, place, topic == FAVOURITE[persona]

    each, group = {}, {}
    for age, puzzle in enumerate(reversed(evidence)):
        for persona, kind, solved in puzzle:
            each.setdefault((persona, kind), [0, 0])[not solved] += FADE ** age
            group.setdefault(similar(persona, kind), [1, 1])[not solved] += FADE ** age
    rates = {}
    for persona, kind in product(LIMIT, kinds):
        right, wrong = each.get((persona, kind), (0, 0))
        g_right, g_wrong = group.get(similar(persona, kind), (1, 1))
        rates[persona, kind] = (right + LEAN * g_right / (g_right + g_wrong)) / (right + wrong + LEAN)
    return rates


def brier_score(puzzle_evidence, rates):
    """Mean squared error of predicted solve probabilities on an unseen puzzle's attempts (lower is better)."""
    if not puzzle_evidence:
        return None
    return sum((rates.get((p, k), 0.5) - (1.0 if ok else 0.0)) ** 2 for p, k, ok in puzzle_evidence) / len(puzzle_evidence)


def expected_off_target(chances, limit):
    """How far from 5-6 a persona should land, working through every way the play can go, give-ups included."""
    states, total = {(0, 0): 1.0}, 0.0
    for chance in sorted(chances, reverse=True):  # people start with what they're surest of
        after = {}
        for (solved, streak), p in states.items():
            if streak == limit:
                total += p * max(LOW - solved, solved - HIGH, 0)
                continue
            for state, q in (((solved + 1, 0), chance), ((solved, streak + 1), 1 - chance)):
                after[state] = after.get(state, 0) + p * q
        states = after
    return total + sum(p * max(LOW - solved, solved - HIGH, 0) for (solved, _), p in states.items())


def expected_mix_cost(mix, rates):
    """Expected total off-target words across all three personas for a given word mix."""
    return sum(
        expected_off_target([rates[p, k] for k, n in mix.items() for _ in range(n)], LIMIT[p])
        for p in LIMIT
    )


def best_mix(mix, evidence):
    """The nearby mix expected to land the personas closest to 5-6, with every topic keeping 2 to 4 words."""
    kinds, rates = list(mix), solve_rates(evidence, mix)

    def cost(counts):
        moves = sum(abs(n - mix[k]) for k, n in zip(kinds, counts)) / 2
        return 0.02 * moves + expected_mix_cost(dict(zip(kinds, counts)), rates)

    def allowed(counts):
        topics = {}
        for k, n in zip(kinds, counts):
            topics[k.split("/")[0]] = topics.get(k.split("/")[0], 0) + n
        return (sum(counts) == 8 and all(2 <= n <= 4 for n in topics.values())
                and sum(abs(n - mix[k]) for k, n in zip(kinds, counts)) <= 2 * MAX_MOVES)

    return dict(zip(kinds, min(filter(allowed, product(range(5), repeat=len(kinds))), key=cost)))


def _diagnosis_summary(plays):
    lines = []
    for p in plays:
        s = p["words_solved"]
        status = "on target" if LOW <= s <= HIGH else ("too easy" if s > HIGH else "too hard")
        wrong_nonempty = sum(1 for a in p["attempts"] if a["guess"] and a["guess"] != "" )
        lines.append(f"- {p['persona']}: {s}/8 ({status}, gave_up={p['gave_up']}, attempts={len(p['attempts'])}, limit={LIMIT[p['persona']]})")
    return "\n".join(lines)


def edit_rules(rules, puzzle, kinds, rates, history, version):
    """Gemini's edits to the clue rules, after code has thrown out any that break the limits. Returns rules, notes, diagnosis."""
    tried = {(p["persona"], a["word"]): a["guess"] for p in puzzle["plays"] for a in p["attempts"]}
    ids = {w["id"] for w in puzzle["words"]}
    names = {w["answer"].lower() for w in puzzle["words"]}

    def outcome(persona, w):
        guess = tried.get((persona, w["id"]))
        said = "not reached" if guess is None else "solved" if guess == w["answer"] else f"guessed {guess}" if guess else "no idea"
        return f"{persona}: {said}"

    gemini.set_role("learner_reflect")
    reply = ask(REFLECT.format(
        scores=scores(puzzle["plays"]),
        summary=_diagnosis_summary(puzzle["plays"]),
        words="\n".join(f"{w['id']} [{kinds[w['id']]}] {w['answer']}: {w['clue']} | " + ", ".join(outcome(p, w) for p in LIMIT)
                        for w in puzzle["words"]),
        rates="\n".join(f"{p}: " + ", ".join(f"{k} {rate:.0%}" for (who, k), rate in rates.items() if who == p) for p in LIMIT),
        rules="\n".join(f"{r['id']}: {r['text']} (off target: {r['results']})" for r in rules) or "none yet",
        history="\n".join(history) or "none yet"), EDITS)
    rules, notes = deepcopy(rules), []  # trial must not mutate active strategy
    for n, e in enumerate(reply["edits"][:MAX_EDITS]):
        text, old = " ".join(e["text"].split()), next((r for r in rules if r["id"] == e["rule_id"]), None)
        if not e["evidence"] or not set(e["evidence"]) <= ids:
            continue  # must cite real words from this puzzle
        if e["action"] == "remove" and old:
            rules.remove(old)
            notes.append(f'Removed rule "{old["text"]}" because {e["why"]}')
            continue
        if not 10 <= len(text) <= 250 or names & _plain_tokens(text):
            continue  # too short/long, or references an answer from this puzzle
        rule = {"id": f"v{version}-{n + 1}", "text": text, "results": []}
        if e["action"] == "edit" and old:
            rules[rules.index(old)] = rule
            notes.append(f'Changed rule "{old["text"]}" to "{text}" because {e["why"]}')
        elif e["action"] == "add" and len(rules) < MAX_RULES:
            rules.append(rule)
            notes.append(f'Added rule "{text}" because {e["why"]}')
    return rules, notes, reply["diagnosis"]


def propose(strategy, puzzle, kinds, evidence, history):
    """A new strategy to try out, the changes in words, and Gemini's diagnosis."""
    version = strategy["version"] + 1
    mix = best_mix(strategy["mix"], evidence)
    rules, notes, diagnosis = edit_rules(strategy["rules"], puzzle, kinds, solve_rates(evidence, mix), history, version)
    moved = [f"{k} {strategy['mix'][k]} to {n}" for k, n in mix.items() if n != strategy["mix"][k]]
    if moved:
        notes.insert(0, "Changed the word mix: " + ", ".join(moved))
    return {"version": version, "mix": mix, "rules": rules}, notes, diagnosis
