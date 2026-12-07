# `pipelines/llm`

Question answering with and without an ontology. `sql`, `kg`, `kg_check` (insurance), `bird_base`, `bird_check` (BIRD) and `map_names`, `map_llm` (drafting a migration mapping).

```mermaid
flowchart LR
    init["__init__.py"]
    ctx["context<br/>data, gold answers, ontology"] --> arms["sql · kg · kg_check<br/>bird_base · bird_check<br/>map_names · map_llm<br/>run_arm · evaluate"] --> compare["compare_llm_arms<br/>paired gaps over questions"]
```

| File | What |
| --- | --- |
| `__init__.py` | The pipeline: its nodes, its `MODELS` and its compare node |

Run: `kedro run --pipeline llm`.
