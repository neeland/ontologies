# `conf/smoke`

Overrides for a fast end-to-end check: `kedro run --env smoke --pipeline offline`.

```mermaid
flowchart LR
    base["conf/base"] --> merge["soft merge"] --> run["kedro run --env smoke"]
    smoke["parameters.yml<br/>fewer papers, triples, epochs, questions"] --> merge
```

| File | What |
| --- | --- |
| `parameters.yml` | Small settings; `reference_setup: false`, so benchmarks report SKIPPED |
