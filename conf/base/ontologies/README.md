# `conf/base/ontologies`

Ontologies written for this repo, in Helix Foundry's TOML format.

```mermaid
flowchart LR
    o["thrombosis_ontology.toml<br/>3 types · 2 links · 1 rule · 3 constraints · 2 questions"] --> load
    m["thrombosis_mappings.toml<br/>Patient · Examination · Laboratory"] --> load["foundry pipeline<br/>namespace thrombosis"]
```

| File | What |
| --- | --- |
| `thrombosis_ontology.toml` | Types, links, a rule, constraints and competency questions over BIRD's thrombosis database |
| `thrombosis_mappings.toml` | Which table and column each type and property is read from |
