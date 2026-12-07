---
marp: true
theme: default
paginate: true
math: katex
title: "05 · Data Migration through an Ontology"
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
# 05 · Data Migration through an Ontology
### The mapping is the migration specification, and the load is its audit: every row is placed, merged, rejected or reported

`kedro run --pipeline foundry --namespaces thrombosis` · `kedro run --pipeline llm --namespaces map_names,map_llm`

**Data:** BIRD's `thrombosis_prediction` database from the Hugging Face Hub [[1](https://huggingface.co/datasets/birdsql/bird_mini_dev)]: a hospital's records, dirty as found. No published number to reconcile: the source row counts are the ground truth.

---

<!-- _class: theory -->

## Theory

**The accounting identity of a migration** (ours): every source row ends in exactly one place.

```math
\text{rows in} \medspace=\medspace \text{objects made} \medspace+\medspace \text{duplicates merged} \medspace+\medspace \text{rows rejected}
```

where an object is made per distinct key; a duplicate is a row whose key another row already has; a rejected row has no key at all

- A migration between two systems maps source to target directly. Through an ontology, each system is mapped once to the shared types.
- Rows that load can still be wrong: an **orphan** refers to an object nobody created, and a **violation** breaks a stated constraint. Both are reported, not dropped.

---

## Core ideas

_Click a panel to open it; work through them in order._

<details>
<summary><b>① Why a hub: mappings add, they do not multiply</b></summary>

$\displaystyle \text{direct: } n(n-1) \text{ mappings for } n \text{ systems} \qquad \text{through an ontology: } 2n$

where $n$ is the number of systems that exchange data; a mapping is one direction between two schemas (our arithmetic, not a measurement)

The second count is only real if the ontology is stable. That is what validation (lesson 03) and the audit below protect.

</details>

<details>
<summary><b>② The mapping file is the specification</b></summary>

`conf/base/ontologies/thrombosis_mappings.toml` says, per table: the row key, which type each row becomes, which column feeds which property, and which links connect the objects of one row. `missing = "report"` on the patient side of an examination means: do not invent a patient, tell me.

It is data, not code: it can be reviewed, diffed and versioned, and `graph.mapped_fields` lists exactly which source columns it reads.

</details>

<details>
<summary><b>③ The audit, table by table</b></summary>

| Table | Rows | Objects | Duplicates | Rejected | Orphans |
| --- | --- | --- | --- | --- | --- |
| Patient | <!--r:audit.patients.rows_in-->1,238<!--/r--> | <!--r:audit.patients.objects_out-->1,238<!--/r--> | <!--r:audit.patients.duplicates-->0<!--/r--> | <!--r:audit.patients.rejected-->0<!--/r--> | <!--r:audit.patients.orphans-->0<!--/r--> |
| Examination | <!--r:audit.examinations.rows_in-->806<!--/r--> | <!--r:audit.examinations.objects_out-->759<!--/r--> | <!--r:audit.examinations.duplicates-->4<!--/r--> | <!--r:audit.examinations.rejected-->43<!--/r--> | <!--r:audit.examinations.orphans-->700<!--/r--> |
| Laboratory | <!--r:audit.labs.rows_in-->13,908<!--/r--> | <!--r:audit.labs.objects_out-->13,908<!--/r--> | <!--r:audit.labs.duplicates-->0<!--/r--> | <!--r:audit.labs.rejected-->0<!--/r--> | <!--r:audit.labs.orphans-->0<!--/r--> |

From `reference/foundry_audit.csv`. Totals: <!--r:thrombosis.rows_in-->15,952<!--/r--> rows, <!--r:thrombosis.objects-->15,905<!--/r--> objects, <!--r:thrombosis.duplicates-->4<!--/r--> duplicates, <!--r:thrombosis.rejected-->43<!--/r--> rejected: the identity holds.

</details>

<details>
<summary><b>④ Orphans: the finding a row count hides</b></summary>

<!--r:thrombosis.orphans-->700<!--/r--> examinations name a patient id that is not in the patient table, so <!--r:thrombosis.required_link_breaks-->691<!--/r--> examination objects lack their required `examination_of` link. A row-count reconciliation of the Examination table alone would pass them all. Only a typed link with `required = true` makes the gap a defect.

The competency question "which examinations has each patient had" still returns walks, only for the examinations whose patient exists.

</details>

<details>
<summary><b>⑤ Constraints find coded values gone wrong</b></summary>

`violation(p) :- Patient(p), p.sex != "F", p.sex != "M".` and two more find <!--r:thrombosis.violations-->57<!--/r--> patients: blank sex, admission codes that are neither `+` nor `-` (blank, or `+(`), first visits dated before birth.

Reported with their keys, so someone can decide: fix at source, transform in the mapping, or accept.

</details>

<details>
<summary><b>⑥ What the migration leaves behind</b></summary>

The mappings read <!--r:thrombosis.columns_mapped_share-->31.2%<!--/r--> of the source columns: this ontology keeps <!--r:audit.labs.columns_mapped-->7<!--/r--> of the laboratory table's <!--r:audit.labs.columns-->44<!--/r-->. `reference/foundry_audit.csv` lists the columns left out per table. Leaving a column out is a decision, and the audit records it.

</details>

<details>
<summary><b>⑦ Who writes the mapping? Drafting it with a language model</b></summary>

For Helix Foundry's sample, a model reads the ontology, each table's columns and three sample rows, and lists the properties each column feeds. Scored per column against the mapping Helix Foundry ships: name matching alone <!--r:map_names.accuracy-->80.0%<!--/r-->, the model <!--r:map_llm.accuracy-->96.0%<!--/r--> of <!--r:map_llm.n_questions-->50<!--/r--> columns; gap <!--r:gap.map_names.map_llm-->0.160 (0.055 to 0.265)<!--/r-->, <!--r:verdict.map_names.map_llm-->real<!--/r-->.

The ontology validates the draft: a target that is not a property of a defined type is dropped and reported (<!--r:map_llm.still_flagged-->0<!--/r--> here). The model's misses are judgement calls a reviewer would settle: a column the reference leaves out because the link is reachable another way, and a type identified only by its name. A draft is a first version for a person to review, as Helix Foundry's own agent treats it.

Limit: one small, clean, well-named schema. Not yet tried on the thrombosis database, where there is no third-party reference mapping.

</details>

---

## In code

```python
g = graph.load(mappings_toml, tables, onto)            # objects, links, lineage
audit = graph.reconcile(g, mappings_toml, tables, onto)   # one row per table mapping
g.orphans[:1]      # {'mapping': 'examinations', 'row': (..), 'bind': 'patient', 'missing': ('Patient', (..,))}
graph.cardinality_breaks(g, onto)[:1]                  # "... has no examination_of link, one is required"
[logic.evaluate(c, g, today) for c in onto.constraints.values()]   # the violating objects
```

Config: `conf/base/parameters_foundry.yml` → `foundry.models.thrombosis`

---

## Results: where every source row went

![w:520](figures/03-audit-thrombosis.png)

| Check | Thrombosis | What a plain row count would say |
| --- | --- | --- |
| Rows traced to an object | <!--r:thrombosis.rows_traced_share-->99.7%<!--/r--> | "99.7% loaded" |
| Orphan references | <!--r:thrombosis.orphans-->700<!--/r--> | nothing |
| Required links missing | <!--r:thrombosis.required_link_breaks-->691<!--/r--> | nothing |
| Constraint violations | <!--r:thrombosis.violations-->57<!--/r--> | nothing |
| Edits blocked of proposed | <!--r:thrombosis.edits_blocked-->2<!--/r--> of <!--r:thrombosis.edits_proposed-->3<!--/r--> | not applicable |

---

## In practice

- **The audit is the deliverable.** A migration sign-off wants to know where every row went and why. The identity, the orphan list and the violation list answer that per table, with keys.
- **Decide, do not drop.** `missing = "report"` and `severity` make each defect a recorded decision. Nothing here repairs data.
- **Cost:** the mapping and the constraints have to be written and owned (here: two short TOML files for three tables).
- **Not covered:** value-level reconciliation of every property (only keys and counts are checked), incremental loads, and target-system load performance.

---

## Questions to take further

- The drafted mapping was scored on a clean, well-named schema. How far does its accuracy fall on cryptic column names (`GOT`, `T-BIL`, `A11`), and do column descriptions bring it back?
- **Not done yet:** load the drafted mapping and compare its audit with the reference mapping's: does a wrong binding show up as orphans or violations?
- The 700 orphan examinations: are they patients of another hospital system, or a key format drift? What would a second source need to supply?
- Which of the laboratory columns left out of the mapping would a downstream report miss first?

---

## Learn more

1. BIRD mini-dev and its SQLite databases on the Hugging Face Hub. [huggingface.co/datasets/birdsql/bird_mini_dev](https://huggingface.co/datasets/birdsql/bird_mini_dev), [huggingface.co/datasets/birdsql/bird-critic-1.0-sqlite](https://huggingface.co/datasets/birdsql/bird-critic-1.0-sqlite)
2. HelixDB. Helix Foundry (Apache 2.0): the `mappings.toml` format. [github.com/HelixDB/helix-foundry](https://github.com/HelixDB/helix-foundry)

_Last reviewed: 2026-11-15_
