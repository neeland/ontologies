# `pipelines/foundry`

The ontology type system, loaded. `acme` (Helix Foundry's sample) and `thrombosis` (BIRD's hospital database).

```mermaid
flowchart LR
    init["__init__.py"]
    acme["acme<br/>build · evaluate"] & thrombosis["thrombosis<br/>build · evaluate"] --> compare["compare_ontologies<br/>leaderboard · migration audit"]
```

| File | What |
| --- | --- |
| `__init__.py` | The pipeline: its nodes, its `MODELS` and its compare node |

Run: `kedro run --pipeline foundry`.
