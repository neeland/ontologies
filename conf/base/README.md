# `conf/base`

The reference setup: what `kedro run` uses, and what the published numbers were made with.

```mermaid
flowchart LR
    p["parameters_graph.yml · parameters_kg.yml<br/>parameters_foundry.yml · parameters_llm.yml"] --> run["kedro run"]
    b["parameters_benchmarks.yml<br/>published values, verdicts"] --> rec["reconcile nodes"]
    g["parameters.yml<br/>reference_setup: true"] --> rec
    c["catalog.yml<br/>dataset factories"] --> run
    m["mlflow.yml"] --> run
    o["ontologies/"] --> run
```

| File | What |
| --- | --- |
| `parameters.yml` | `reference_setup`: benchmarks are reconciled only when true |
| `parameters_graph.yml` | ogbn-arxiv source and the GCN's settings |
| `parameters_kg.yml` | FB15k-237 source and DistMult's settings |
| `parameters_foundry.yml` | The two ontologies, their sources and the proposed edits |
| `parameters_llm.yml` | Benchmarks, databases, the model and each arm |
| `parameters_benchmarks.yml` | Published results with source, tolerance and verdict |
| `catalog.yml` | One factory per kind of output, for every namespace |
| `mlflow.yml` | Tracking in `mlflow.db` |
