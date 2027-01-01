# Bayesian Surrogate + Clue-Tier Evaluation

Model: `gemini-3.5-flash-lite` · Player SHA-256: `fed14288786c9bad...` · LLM cache hits: `15`

| Arm | Mean off-target | On-target rate | Mean solved | Held-out Brier |
|---|---:|---:|---:|---:|
| Baseline (`w=0`, tier 1) | **2.33** | 44% (4/9) | 6.22 | 0.2500 |
| Surrogate (`w_map`, tiers 1–3 + MC) | **0.67** | 78% (7/9) | 5.67 | **0.1080** |
