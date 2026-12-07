# `src/ontologies`

The package behind the lessons: data loaders, models, the ontology type system, the
language-model harness and the Kedro pipelines that run them.

```mermaid
flowchart LR
    data["data.py<br/>pinned downloads"] --> pipes["pipelines/"]
    models["models/<br/>GCN · DistMult"] --> pipes
    onto["ontology/<br/>types · mappings · rules"] --> pipes
    llm["llm/<br/>client · benchmarks · checks"] --> pipes
    pipes --> bench["benchmarks.py<br/>PASS / FAIL vs the paper"]
    pipes --> find["findings.py<br/>is a gap real?"]
    pipes --> plots["plots.py"]
    reg["pipeline_registry.py"] --> pipes
    settings["settings.py"] --> hooks["hooks.py<br/>MLflow figures · audit"]
    main["__main__.py<br/>kedro run"] --> reg
    nb["notebook.py<br/>run and inspect from a notebook"] --> reg
    metrics["metrics.py<br/>mean, sd, MLflow shape"] --> pipes
    init["__init__.py<br/>version"]
```

| File | What |
| --- | --- |
| `__init__.py` | The package version, which travels with every frozen run |
| `__main__.py` | `python -m ontologies` behaves like `kedro run` |
| `data.py` | Every download, pinned: ogbn-arxiv, FB15k-237, BIRD, Helix Foundry's sample, the insurance benchmark |
| `benchmarks.py` | Reconcile a model's metrics to its published value: PASS, FAIL or SKIPPED |
| `findings.py` | Paired gaps between methods with 95% intervals, Holm-adjusted |
| `metrics.py` | Mean and sd over seeds; the shape MLflow wants |
| `plots.py` | Bars, curves, stacked audit bars and gap intervals |
| `hooks.py` | `MlflowFigureHook` and `AuditHook` (seconds and rows of every step) |
| `settings.py` | Kedro settings: config loader and hooks |
| `pipeline_registry.py` | `graph`, `kg`, `foundry`, `llm`, and `offline` (no language model) |
| `notebook.py` | Run a pipeline and read its tables from a notebook |
