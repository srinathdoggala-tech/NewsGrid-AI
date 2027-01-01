"""Run: python test_leakage.py (AST firewall, zero-leakage prompt audit, LLM cache replay, and frozen-player hash lock)"""
import ast
import json
import os
import tempfile
from pathlib import Path

import gemini
import player
from check_puzzle import LIMIT

# 1. AST firewall: player.py must NEVER import creator, learner, surrogate, run, metrics, or label
tree = ast.parse(Path("player.py").read_text(encoding="utf-8"))
forbidden = {"creator", "learner", "surrogate", "run", "metrics", "label"}
imported = set()
for node in ast.walk(tree):
    if isinstance(node, ast.Import):
        imported.update(alias.name.split(".")[0] for alias in node.names)
    elif isinstance(node, ast.ImportFrom) and node.module:
        imported.add(node.module.split(".")[0])
bad_imports = imported & forbidden
assert not bad_imports, f"player.py violates AST isolation firewall: {bad_imports}"

# 2. Prompt leakage audit: answers, source URLs, and topic labels must NEVER appear in player solve prompts
sample = json.load(open("sample_puzzle.json", encoding="utf-8"))
answers = [w["answer"] for w in sample["words"]]
urls = [w["source"]["url"] for w in sample["words"]]
memory = {"notes": ["Safe memory note."], "headlines": ["Safe headline."]}
prompts = []
orig_ask = player.ask
try:
    player.ask = lambda p, s, **kw: (prompts.append(p), [])[1]
    player.play(sample, "sports_fan", memory)
    assert prompts, "expected player solve prompts"
    for p in prompts:
        for ans in answers:
            assert ans not in p, f"answer {ans} leaked into player prompt!"
        for url in urls:
            assert url not in p, f"source URL {url} leaked into player prompt!"
        assert '"topic"' not in p and "published_date" not in p
finally:
    player.ask = orig_ask

# 3. Frozen-player SHA-256 lock changes when model/temp config changes
fp1 = player.player_fingerprint()
assert len(fp1) == 64
orig_temp = os.environ.get("GEMINI_TEMPERATURE")
try:
    os.environ["GEMINI_TEMPERATURE"] = "0.7"
    fp2 = player.player_fingerprint()
    assert fp1 != fp2, "player_fingerprint must change when temperature changes"
finally:
    if orig_temp is None:
        os.environ.pop("GEMINI_TEMPERATURE", None)
    else:
        os.environ["GEMINI_TEMPERATURE"] = orig_temp
assert player.player_fingerprint() == fp1

# 4. Content-addressed LLM cache works in replay mode with zero HTTP calls
orig_cache_dir = gemini.CACHE_DIR
orig_mode = os.environ.get("LLM_CACHE_MODE")
orig_post = gemini._post
try:
    gemini.CACHE_DIR = Path(tempfile.mkdtemp()) / "llm_cache"
    os.environ["LLM_CACHE_MODE"] = "auto"
    calls = [0]
    def fake_post(body, model=None):
        calls[0] += 1
        return {"candidates": [{"content": {"parts": [{"text": '{"v": 42}'}]}}], "usageMetadata": {}}
    gemini._post = fake_post
    assert gemini.ask("cache-test-prompt", {"type": "object"}) == {"v": 42}
    assert calls[0] == 1
    os.environ["LLM_CACHE_MODE"] = "replay"
    assert gemini.ask("cache-test-prompt", {"type": "object"}) == {"v": 42}
    assert calls[0] == 1, "replay mode must hit cache without calling HTTP"
    try:
        gemini.ask("uncached-prompt", {"type": "object"})
        raise AssertionError("replay mode must fail fast on cache miss")
    except SystemExit:
        pass
finally:
    gemini.CACHE_DIR = orig_cache_dir
    gemini._post = orig_post
    if orig_mode is None:
        os.environ.pop("LLM_CACHE_MODE", None)
    else:
        os.environ["LLM_CACHE_MODE"] = orig_mode

print("leakage, lock & cache tests passed")
