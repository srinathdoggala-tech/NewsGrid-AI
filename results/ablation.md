# Ablation Study (Unseen Days)

Isolates word-mix optimization from clue-rule edits across 3 unseen days (3 plays/puzzle).

| Arm | Mix | Rules | Mean off-target | On-target rate | Mean solved |
|---|---|---|---:|---:|---:|
| `first` | v0 (`3H/5A`) | none | **0.44** | 85% (23/27) | 5.82 |
| `mix_only` | v1 | none | **1.56** | 67% (18/27) | 6.22 |
| `rules_only` | v0 (`3H/5A`) | v1 | **2.67** | 26% (7/27) | 5.96 |
| `learned` | v1 | v1 | **3.11** | 26% (7/27) | 7.04 |
