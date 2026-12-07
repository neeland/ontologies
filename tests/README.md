# `tests`

Each test states a fact a lesson relies on. None calls a language model or downloads data.

```mermaid
flowchart LR
    t["test_core.py"] --> a["ontology: validation, paths,<br/>load audit, rules, guarded edits"]
    t --> b["models: adjacency, type constraints"]
    t --> c["queries: answer matching,<br/>SPARQL and SQL checks"]
    t --> d["reconciliation, gaps,<br/>benchmarks name their source"]
    t --> e["lessons and README<br/>agree with reference/"]
```

| File | What |
| --- | --- |
| `test_core.py` | All of the above; `pytest -q` |
