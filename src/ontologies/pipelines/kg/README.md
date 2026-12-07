# `pipelines/kg`

Knowledge-graph embeddings on FB15k-237. `distmult`, ranked over all entities and over each relation's range.

```mermaid
flowchart LR
    init["__init__.py"]
    load_fb15k237 --> distmult["distmult<br/>fit"] --> rank["rank_test_queries<br/>plain and typed"] --> evaluate --> compare["compare_kg_models<br/>paired gap over queries"]
```

| File | What |
| --- | --- |
| `__init__.py` | The pipeline: its nodes, its `MODELS` and its compare node |

Run: `kedro run --pipeline kg`.
