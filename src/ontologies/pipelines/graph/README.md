# `pipelines/graph`

Graph networks on ogbn-arxiv. `mlp` and `gcn`: the same network without and with the citation graph.

```mermaid
flowchart LR
    init["__init__.py"]
    load_arxiv --> mlp["mlp<br/>fit · evaluate"] & gcn["gcn<br/>fit · evaluate"] --> compare["compare_graph_models<br/>paired gap over test papers"]
```

| File | What |
| --- | --- |
| `__init__.py` | The pipeline: its nodes, its `MODELS` and its compare node |

Run: `kedro run --pipeline graph`.
