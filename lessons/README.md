# `lessons`

Marp slide decks, one per topic; they also read as pages on GitHub. Numbers are filled from
`reference/` and figures come from pipeline runs. To be drilled on a deck rather than read
it, ask your agent "teach me <the lesson's topic>, from lessons/<deck>" (the vendored
`socratic-tutor` skill).

```mermaid
flowchart LR
    l0["00 Quickstart"] --> l1["01 Graph Networks"] --> l2["02 Knowledge Graphs"] --> l3["03 The Ontology Type System"]
    l3 --> l4["04 Ontologies for LLM Applications"] & l5["05 Data Migration through an Ontology"]
    ref["reference/"] --> l0
    figs["figures/"] --> l1
```

| Deck | Pipeline |
| --- | --- |
| `00 Quickstart.md` | all |
| `01 Graph Networks.md` | `graph` |
| `02 Knowledge Graphs and Type Constraints.md` | `kg` |
| `03 The Ontology Type System.md` | `foundry` |
| `04 Ontologies for LLM Applications.md` | `llm` |
| `05 Data Migration through an Ontology.md` | `foundry` |

Present: `npx @marp-team/marp-cli@4.5.1 --html -s lessons`.
