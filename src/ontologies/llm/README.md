# `llm`

Asking a language model for queries, and checking them against an ontology without one.

```mermaid
flowchart LR
    q["question"] --> prompt["prompt<br/>schema or ontology"] --> client["client.py<br/>ask (cached)"] --> query["SQL or SPARQL"]
    query --> check{"ontology check"}
    check -- errors --> repair["repair prompt"] --> client
    check -- clean --> run["run and score"]
    kgqa["kgqa.py<br/>insurance: R2RML graph,<br/>domain and range rules"] --> check
    bird["bird.py<br/>BIRD: profiled ontology,<br/>values and links"] --> check
    mapping["mapping.py<br/>draft a migration mapping,<br/>validate, score per column"] --> client
    init["__init__.py"]
```

| File | What |
| --- | --- |
| `client.py` | One `ask` for the Claude Code CLI, the Anthropic API or Hugging Face Inference Providers (`ONT_LLM=hf`); every answer cached as JSON |
| `kgqa.py` | The insurance benchmark: tables, knowledge graph, reference queries, scoring, and the SPARQL check |
| `bird.py` | BIRD mini-dev: the published prompt, an ontology profiled from each database, and the SQL check |
| `mapping.py` | Draft which property each source column feeds (by name, or with the model) and score it against Helix Foundry's reference mapping |
| `__init__.py` | Marks the package |
