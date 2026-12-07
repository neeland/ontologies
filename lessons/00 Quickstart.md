---
marp: true
theme: default
paginate: true
math: katex
title: "00 · Quickstart"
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
# 00 · Quickstart
### What does an ontology add to a graph, to a language-model application and to a data migration?

`scripts/setup.sh` · `kedro run --env smoke --pipeline offline` · `kedro run`

**Reference run:** version <!--r:env.version-->0.1.0<!--/r-->, frozen <!--r:env.frozen-->2026-11-15<!--/r-->; language model: <!--r:env.llm-->haiku via claude (2.1.325 (Claude Code))<!--/r-->

---

<!-- _class: theory -->

## The course in one slide

| Lesson | Idea | Measured on |
| --- | --- | --- |
| 01 | Links carry information: a graph network beats the same network without the graph | ogbn-arxiv (Hub) |
| 02 | Typed links are a prior: a relation's range removes impossible answers, and some possible ones | FB15k-237 (Hub) |
| 03 | An ontology is a type system for questions, data and edits | Helix Foundry's sample; BIRD thrombosis (Hub) |
| 04 | For a language model: the ontology as context, as a check, and as the reason to repair | Insurance benchmark; BIRD (Hub) |
| 05 | For a migration: the mapping is the specification, the load is the audit | BIRD thrombosis (Hub) |

- Each lesson reproduces or compares with a named published result, and says which.
- Every number on a slide is filled from `reference/`; every generated query is in `reference/llm_answers.csv`.

---

## Core ideas

_Click a panel to open it; work through them in order._

<details>
<summary><b>① What an ontology is, in this course</b></summary>

Palantir's definition: "An object type defines an entity or event in an organization. A property defines the object type's characteristics. A link type defines the relationship between two object types. An action type defines how an object type can be modified." (Foundry documentation, Core concepts.)

In code: `[types.*]`, `[links.*]`, `[rules.*]`, `[constraints.*]` and `[cq.*]` tables in a TOML file, the format Helix Foundry (open source) uses.

</details>

<details>
<summary><b>② One thread: a schema is a constraint on what can be true</b></summary>

Lesson 02 induces it from data (a relation's range). Lesson 03 lets a person declare it. Lesson 04 applies it to a model's query. Lesson 05 applies it to rows arriving from another system. The mechanism is the same each time: reject what the types rule out, and say why.

</details>

<details>
<summary><b>③ How a result is checked</b></summary>

A model with a like-for-like published number is reconciled: PASS or FAIL against the paper's table, with a tolerance fixed before the run (`conf/base/parameters_benchmarks.yml`). Reference run: <!--r:count.PASS-->3<!--/r--> PASS, <!--r:count.FAIL-->1<!--/r--> FAIL.

A result that cannot be like-for-like (a different language model, a subset of a benchmark) is recorded as COMPARABLE with what differs. It is never reported as a PASS.

</details>

<details>
<summary><b>④ How a gap is read</b></summary>

`A → B: gap (interval)` is A's loss minus B's, paired over the same test units (papers, queries, questions), with the 95% interval of the paired differences. A gap is called real only if its Holm-adjusted p-value is below 0.05 (`findings.py`).

</details>

<details>
<summary><b>⑤ Data: real and dirty</b></summary>

A clean sample proves a method runs. It takes dirty data to show what a method catches: a time-based split, coded values, orphan keys. Four of the six datasets are read from the Hugging Face Hub at pinned revisions ([Papers and Data](../Papers%20and%20Data.md)).

</details>

<details>
<summary><b>⑥ What is not here yet</b></summary>

Helix Foundry itself has not been run (the pipelines read its format and sample; `scripts/helix_foundry.sh` starts the product). No language model drafts an ontology. No agent uses the ontology as tools. These are the next experiments, named at the end of lessons 03 to 05.

</details>

---

## Results at a glance

| | Finding | Evidence (reference run) |
| --- | --- | --- |
| 1 | The citation graph helps | MLP <!--r:mlp.test_accuracy-->55.8%<!--/r-->, GCN <!--r:gcn.test_accuracy-->71.8%<!--/r-->; gap <!--r:gap.mlp.gcn-->0.160 (0.156 to 0.164)<!--/r-->, <!--r:verdict.mlp.gcn-->real<!--/r--> |
| 2 | An induced schema helps where it is right, costs where it is incomplete | MRR <!--r:distmult.mrr-->0.269<!--/r--> → <!--r:distmult.mrr_typed-->0.268<!--/r--> overall; inside the range <!--r:distmult.mrr_inside-->0.314<!--/r--> → <!--r:distmult.mrr_typed_inside-->0.322<!--/r-->; <!--r:distmult.outside_share-->16.8%<!--/r--> of answers excluded |
| 3 | A dirty source loads with its defects named | thrombosis: <!--r:thrombosis.orphans-->700<!--/r--> orphans, <!--r:thrombosis.violations-->57<!--/r--> violations; Acme: <!--r:acme.orphans-->0<!--/r--> and <!--r:acme.violations-->0<!--/r--> |
| 4 | Ontology as context | insurance: SQL <!--r:sql.accuracy-->64.5%<!--/r-->, ontology <!--r:kg.accuracy-->96.8%<!--/r-->; gap <!--r:gap.sql.kg-->0.323 (0.148 to 0.497)<!--/r-->, <!--r:verdict.sql.kg-->real<!--/r--> |
| 5 | Ontology as check | BIRD: <!--r:bird_base.accuracy-->60.2%<!--/r--> → <!--r:bird_check.accuracy-->64.0%<!--/r-->; gap <!--r:gap.bird_base.bird_check-->0.038 (0.010 to 0.065)<!--/r-->, <!--r:verdict.bird_base.bird_check-->real<!--/r--> |
| 6 | Drafting a migration mapping | columns bound as the reference binds them: names <!--r:map_names.accuracy-->80.0%<!--/r-->, model <!--r:map_llm.accuracy-->96.0%<!--/r-->; gap <!--r:gap.map_names.map_llm-->0.160 (0.055 to 0.265)<!--/r-->, <!--r:verdict.map_names.map_llm-->real<!--/r--> |

---

## Run it

```bash
scripts/setup.sh && source .venv/bin/activate
kedro run --env smoke --pipeline offline      # graph, kg, foundry: small and fast, no model calls
kedro run --pipeline foundry                  # seconds
kedro run --pipeline llm --namespaces sql,kg  # calls the model (cached afterwards)
scripts/mlflow_ui.sh                          # browse runs
```

---

## Learn more

- [Papers and Data](../Papers%20and%20Data.md): every source, with revisions and licences
- [AGENTS.md](../AGENTS.md): the rules the repo is kept to

_Last reviewed: 2026-11-15_
