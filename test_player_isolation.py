"""AST isolation and blind-player constraint tests (stdlib only, no API calls)."""
import ast
from pathlib import Path
from unittest import mock

import player

ROOT = Path(__file__).resolve().parent
FORBIDDEN_IMPORTS = {
    "creator",
    "surrogate",
    "surrogate_run",
    "learner",
    "run",
    "metrics",
    "build_site",
    "build_pdf",
    "wordfreq_in",
    "bench",
    "retrieval_check",
}


def test_player_ast_imports_are_isolated():
    src = (ROOT / "player.py").read_text(encoding="utf-8")
    tree = ast.parse(src, filename="player.py")
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    bad = sorted(imported & FORBIDDEN_IMPORTS)
    assert not bad, f"player.py imports forbidden creator/eval modules: {bad}"


def test_player_prompt_never_exposes_answers_and_enforces_constraints():
    puzzle = {
        "puzzle_id": "iso-test",
        "news_date": "2027-01-01",
        "grid": ["CAT######", "A########", "R########"] + ["#" * 9] * 6,
        "words": [
            {
                "id": "1A",
                "direction": "across",
                "row": 1,
                "col": 1,
                "answer": "CAT",
                "clue": "Small domestic feline",
                "topic": "entertainment",
                "source": {"title": "Feline photo wins award", "url": "https://example.com/a", "published_date": "2027-01-01"},
            },
            {
                "id": "1D",
                "direction": "down",
                "row": 1,
                "col": 1,
                "answer": "CAR",
                "clue": "Four-wheeled road vehicle",
                "topic": "current_affairs",
                "source": {"title": "New electric vehicle launched", "url": "https://example.com/b", "published_date": "2027-01-01"},
            },
        ],
    }
    articles = [
        {"title": "Feline photo wins award", "text": "A tabby cat won first prize.", "topic": "entertainment", "url": "https://example.com/a", "published_date": "2027-01-01"},
        {"title": "New electric vehicle launched", "text": "The car has 500 km range.", "topic": "current_affairs", "url": "https://example.com/b", "published_date": "2027-01-01"},
    ]
    memory = {"headlines": ["Feline photo wins award", "New electric vehicle launched"], "notes": ["tabby feline prize"]}
    seen_prompts = []
    calls = {"n": 0}

    def fake_ask(prompt, schema, **kwargs):
        seen_prompts.append(prompt)
        calls["n"] += 1
        if calls["n"] == 1:
            # First pass: CAT (valid) and COBRA (wrong length + crossing conflict check)
            return [{"word": "1A", "guess": "CAT"}, {"word": "1D", "guess": "COBRA"}]
        # Retry prompt for 1D: return valid crossing-consistent CAR
        return [{"word": "1D", "guess": "CAR"}]

    with mock.patch.object(player.gemini, "ask", side_effect=fake_ask):
        res = player.play(puzzle, "sports_fan", memory)

    assert res["words_solved"] == 2
    assert res["gave_up"] is False
    assert player.LAST_PLAY_STATS["sports_fan"]["fixed_by_retry"] == 1
    for pr in seen_prompts:
        assert '"answer"' not in pr.lower(), f"answer key field leaked in prompt: {pr[:120]}"
        assert "CAT" not in pr and "CAR" not in pr, "solution leaked into player prompt"


def test_player_fingerprint_is_deterministic_sha256():
    fp1 = player.player_fingerprint()
    fp2 = player.player_fingerprint()
    assert fp1 == fp2
    assert len(fp1) == 64 and all(c in "0123456789abcdef" for c in fp1)


if __name__ == "__main__":
    test_player_ast_imports_are_isolated()
    test_player_prompt_never_exposes_answers_and_enforces_constraints()
    test_player_fingerprint_is_deterministic_sha256()
    print("test_player_isolation.py: 3/3 PASSED")
