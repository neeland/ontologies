---
marp: true
theme: default
paginate: true
math: katex
title: "03 · The Ontology Type System"
style: |
  details { border: 1px solid rgba(140,149,159,.45); border-radius: 8px; padding: .25em .8em; margin: .35em 0; font-size: .72em; }
  summary { cursor: pointer; font-size: 1.15em; }
  details[open] { background: rgba(140,149,159,.08); }
  section:has(details[open]) details:not([open]) { display: none; }
  section.theory { font-size: 23px; }
  section.theory p { margin: .45em 0; }
  table { font-size: .68em; }
---

<!-- _class: lead -->
# 03 · The Ontology Type System
### Object types, link types, rules and actions: a schema that checks questions, data and edits before anything runs

`kedro run --pipeline foundry`

**Sources:** Palantir Foundry's Ontology documentation [1][[2](https://www.palantir.com/docs/foundry/ontology/core-concepts)] for the concepts; Helix Foundry [[3](https://github.com/HelixDB/helix-foundry)] for an open format and a sample to load. No published number to reconcile: the source tables' own row counts are the ground truth.

---

<!-- _class: theory -->

## Theory

**An ontology, as Palantir defines it** [[2](https://www.palantir.com/docs/foundry/ontology/core-concepts)]: "An object type defines an entity or event in an organization. A property defines the object type's characteristics. A link type defines the relationship between two object types. An action type defines how an object type can be modified."

**As a type system:** a link is a typed edge, and a path is well-typed only if each step leaves the type the walk is on:

```math
\ell : S \to T \qquad\Rightarrow\qquad S \xrightarrow{\medspace\ell\medspace} T \medspace\text{ and }\medspace T \xleftarrow{\medspace\ell\medspace} S \medspace\text{ are the only valid steps along } \ell
```

where $\ell$ = a link type (for example `contact_at`); $S$, $T$ = the object types it leaves and reaches (`Contact`, `Account`); in a path, `link>` walks it forwards and `<link` backwards

- Lesson 02 induced a relation's range from data. Here a person declares it, and the data is checked against it.
- The same definition checks three things: the questions you want answered, the rows you load, and the edits anyone (or any agent) proposes.

---

## Core ideas

_Click a panel to open it; work through them in order._

<details>
<summary><b>① Semantic and kinetic: the two halves</b></summary>

Palantir's overview [[1](https://www.palantir.com/docs/foundry/ontology/overview)] splits the Ontology into "semantic elements (objects, properties, links) and kinetic elements (actions, functions, dynamic security)". Its table of parallels [[2](https://www.palantir.com/docs/foundry/ontology/core-concepts)]: dataset ↔ object type, row ↔ object, column ↔ property, join ↔ link type.

| Palantir Foundry [[2](https://www.palantir.com/docs/foundry/ontology/core-concepts)] | Helix Foundry `ontology.toml` [[3](https://github.com/HelixDB/helix-foundry)] | This repo |
| --- | --- | --- |
| Object type, property | `[types.X]` with `props`, `key` | `schema.ObjectType` |
| Link type | `[links.x]` with `from`, `to`, `cardinality`, `required` | `schema.LinkType` |
| Function (logic over objects) | `[rules.x]` in Datalog | `logic.evaluate` |
| Action type (governed edits) | not in the format; `[constraints.x]` say what must never hold | `logic.apply_action` (ours) |
| (none) | `[cq.X]`: competency questions with a path | `Ontology.check_path` |

The action row is this repo's addition, not Helix Foundry's.

</details>

<details>
<summary><b>② Validation: a definition either type-checks or says why not</b></summary>

`Ontology.validate()` reports every broken reference in words: a link to an undefined type, a key that is not a property, a rule naming an unknown type, a question whose path does not type-check. Helix Foundry's Go validator (`backend/ontology/ontology.go`) does the same for its JSON form and caps the list at 20 problems.

Both ontologies here validate with <!--r:acme.definition_problems-->0<!--/r--> and <!--r:thrombosis.definition_problems-->0<!--/r--> problems. A test breaks one on purpose and checks the message names the link.

</details>

<details>
<summary><b>③ Competency questions are paths</b></summary>

Helix Foundry's agent writes the questions the ontology must answer first, each with a path, for example `["Account", "<subscription_of", "Subscription", "<invoice_for", "Invoice"]`.

A path can fail twice: it does not type-check (the ontology is wrong), or it type-checks and the loaded graph has no such walk (the data is missing). For Acme Corp, <!--r:acme.questions_answered-->6<!--/r--> of <!--r:acme.n_questions-->9<!--/r--> questions have answers from the tables. The other three need `Conversation` and `Commitment` objects, which Helix Foundry extracts from documents with a language model: this repo loads tables only.

</details>

<details>
<summary><b>④ Mappings: where each object comes from</b></summary>

`mappings.toml` binds each table row to objects: a key, properties, optional transforms (`upper`, `lower`, `collapse_ws`). `missing = "create"` makes the object; `missing = "report"` refers to one another mapping must create. Every object keeps its lineage (table and row key).

</details>

<details>
<summary><b>⑤ Rules derive, constraints forbid</b></summary>

`renewal_due(s) :- Subscription(s), s.status != "canceled", s.current_term_end != null, s.current_term_end <= today + 90d.`

`violation(t) :- Ticket(t), t.closed_at < t.opened_at.`

The evaluator reads one variable, one type and comparisons; anything else raises `Unsupported` rather than being skipped. `today` is a parameter (<!--r:env.frozen-->2026-11-15<!--/r--> run, `today: 2026-11-14`). Acme: <!--r:acme.derived_facts-->14<!--/r--> subscriptions due for renewal, <!--r:acme.violations-->0<!--/r--> violations.

</details>

<details>
<summary><b>⑥ Actions: an edit is checked before it lands</b></summary>

`apply_action` refuses an edit if the object does not exist, the property is not on its type, or a `severity = "block"` constraint would hold afterwards. Of <!--r:acme.edits_proposed-->4<!--/r--> proposed edits to one Acme ticket, <!--r:acme.edits_blocked-->3<!--/r--> are refused: a close date before the open date, a property that does not exist, a ticket that does not exist.

`logic.tools` turns the ontology into <!--r:acme.n_tools-->26<!--/r--> tool definitions (JSON Schema): read, traverse and guarded-edit. An agent given these can only name things that exist.

</details>

---

## In code

```python
onto = Ontology.parse(ontology_toml, items)      # types, links, rules, constraints, questions
assert onto.validate() == []                     # the definition type-checks
g = graph.load(mappings_toml, tables, onto)      # rows -> typed objects and links, with lineage
logic.evaluate(onto.rules["renewal_due"], g, today)          # derived facts
logic.apply_action(g, onto, ("Ticket", ("T-4101",)), {"closed_at": "2000-01-01T00:00:00Z"}, today)
# {'applied': False, 'reason': 'blocked by constraint ticket_closed_after_opened: ...'}
```

Config: `conf/base/parameters_foundry.yml`; our ontology: `conf/base/ontologies/thrombosis_ontology.toml`

---

## Results: a clean sample and a dirty database

| | Acme Corp (Helix sample) | Thrombosis (BIRD, Hub) |
| --- | --- | --- |
| Types, link types | <!--r:acme.n_types-->9<!--/r-->, <!--r:acme.n_link_types-->11<!--/r--> | <!--r:thrombosis.n_types-->3<!--/r-->, <!--r:thrombosis.n_link_types-->2<!--/r--> |
| Source rows → objects | <!--r:acme.rows_in-->1,121<!--/r--> → <!--r:acme.objects-->1,124<!--/r--> | <!--r:thrombosis.rows_in-->15,952<!--/r--> → <!--r:thrombosis.objects-->15,905<!--/r--> |
| Rows with no key (rejected) | <!--r:acme.rejected-->0<!--/r--> | <!--r:thrombosis.rejected-->43<!--/r--> |
| References to nothing (orphans) | <!--r:acme.orphans-->0<!--/r--> | <!--r:thrombosis.orphans-->700<!--/r--> |
| Required links missing | <!--r:acme.required_link_breaks-->0<!--/r--> | <!--r:thrombosis.required_link_breaks-->691<!--/r--> |
| Constraint violations | <!--r:acme.violations-->0<!--/r--> | <!--r:thrombosis.violations-->57<!--/r--> |
| Verdict | <!--r:finding.acme.verdict-->complete and clean<!--/r--> | <!--r:finding.thrombosis.verdict-->loaded with reported defects<!--/r--> |

Acme has three more objects than rows because `Plan` objects are made from a column of `subscriptions`.

![w:520](figures/03-defects.png)

---

## In practice

- **One definition, three checks.** Questions, loads and edits are tested against the same types, so a renamed link breaks loudly in all three places.
- **A clean sample proves nothing.** Acme loads with no defect. The hospital database does not: most examinations name a patient that is not in the patient table. Lesson 05 reads that as a migration.
- **What it costs:** someone has to write and own the definition. Helix Foundry drafts it with an agent and asks a person to review; this repo did not run that agent.
- **What it does not do:** it checks structure and stated rules. A wrong but well-typed value passes.

---

## Questions to take further

- Helix Foundry's agent drafts an ontology from tables and a goal. How close does a drafted ontology for the thrombosis database come to the hand-written one here, type by type and link by link?
- Three Acme questions need objects extracted from documents. What share of those extractions survive the constraints?
- Which of Palantir's kinetic elements (action types with side effects, functions, dynamic security [[1](https://www.palantir.com/docs/foundry/ontology/overview)]) have no counterpart in an open format yet?

---

## Learn more

1. Palantir. Ontology building: overview. Foundry documentation. [palantir.com/docs/foundry/ontology/overview](https://www.palantir.com/docs/foundry/ontology/overview)
2. Palantir. Core concepts. Foundry documentation. [palantir.com/docs/foundry/ontology/core-concepts](https://www.palantir.com/docs/foundry/ontology/core-concepts)
3. HelixDB. Helix Foundry (Apache 2.0), commit a758e3a. [github.com/HelixDB/helix-foundry](https://github.com/HelixDB/helix-foundry)

_Last reviewed: 2026-11-15_
