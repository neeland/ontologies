# `pipelines`

One Kedro pipeline per lesson topic. Every model is a namespace with the same four nodes.

```mermaid
flowchart LR
    subgraph common["common.py: model_pipeline"]
        fit --> evaluate --> figures
        evaluate --> reconcile
    end
    graph_["graph/"] --> common
    kg["kg/"] --> common
    foundry["foundry/"] --> common
    llm["llm/"] --> common
    common --> compare["compare node<br/>leaderboard · findings"]
    init["__init__.py"]
```

| File | What |
| --- | --- |
| `common.py` | `model_pipeline`: fit, evaluate, figures, reconcile for one namespace |
| `__init__.py` | Marks the package |
