# `ontology`

The ontology type system, in Helix Foundry's open TOML format: what Palantir calls object
types, link types and action types.

```mermaid
flowchart LR
    toml["ontology.toml"] --> schema["schema.py<br/>types · links · questions<br/>validate, check_path"]
    maps["mappings.toml"] --> graph["graph.py<br/>load · reconcile"]
    tables[("source tables")] --> graph
    schema --> graph
    graph --> g["typed object graph<br/>+ orphans, rejected, lineage"]
    schema --> logic["logic.py<br/>rules · constraints<br/>apply_action · tools"]
    g --> logic
    init["__init__.py"]
```

| File | What |
| --- | --- |
| `schema.py` | Parse a definition; report every broken reference; type-check a question's path |
| `graph.py` | Apply table mappings, build the graph, and audit the load as a migration |
| `logic.py` | Evaluate Datalog rules and constraints; refuse an edit that would break one; emit agent tool definitions |
| `__init__.py` | Marks the package |
