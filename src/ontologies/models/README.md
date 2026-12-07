# `models`

The two learned models. Each docstring names its paper and every deviation from it.

```mermaid
flowchart LR
    arxiv[("ogbn-arxiv")] --> gnn["gnn.py<br/>GCN, MLP"] --> acc["test accuracy per seed"]
    fb[("FB15k-237")] --> kge["kge.py<br/>DistMult, 1-N scoring"] --> ranks["rank of the truth"]
    kge --> types["type constraints<br/>range of each relation"] --> ranks
    init["__init__.py"]
```

| File | What |
| --- | --- |
| `gnn.py` | Graph convolutional network and the same network without the graph |
| `kge.py` | DistMult embeddings, filtered ranking, and candidates restricted to a relation's range |
| `__init__.py` | Marks the package |
