# `reference`

The frozen reference run: the only source of the numbers in the lessons and the README.

```mermaid
flowchart LR
    run["kedro run (conf/base)"] --> freeze["scripts/freeze_reference.py"] --> files["metrics.csv · reconciliation.csv<br/>*_findings.csv · foundry_audit.csv<br/>llm_answers.csv · environment.json"]
    files --> fill["scripts/fill_results.py"] --> docs["lessons · README"]
```

| File | Holds |
| --- | --- |
| `metrics.csv` | Every metric of every model |
| `reconciliation.csv` | Paper value, this repo's value, tolerance, PASS/FAIL, source |
| `graph_findings.csv`, `kg_findings.csv`, `llm_findings.csv` | Which gaps between methods are real |
| `foundry_findings.csv` | One row per ontology: what loaded and what was reported |
| `foundry_audit.csv` | The migration audit, one row per table mapping |
| `llm_answers.csv` | Every question, the query the model wrote, repairs and whether it was right |
| `environment.json` | Date, commit, device, language model and package versions |
