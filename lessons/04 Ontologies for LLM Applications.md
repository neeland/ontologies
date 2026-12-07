---
marp: true
theme: default
paginate: true
math: katex
title: "04 · Ontologies for LLM Applications"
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
# 04 · Ontologies for LLM Applications
### Give the model the business's words instead of the database's, then check what it writes against them

`kedro run --pipeline llm` (calls a language model; answers are cached)

**Compares with:** Sequeda, Allemang & Jacob (2023) [[1](https://arxiv.org/abs/2311.07509)], Table 1; Allemang & Sequeda (2024) [[2](https://arxiv.org/abs/2405.11706)]; the BIRD mini-dev dataset card's baseline [[3](https://huggingface.co/datasets/birdsql/bird_mini_dev)]. All three are COMPARABLE, not like-for-like: see "What differs".

---

<!-- _class: theory -->

## Theory

**Three ways to use an ontology around a language model**

| | What the model is given | What checks its output |
| --- | --- | --- |
| Context | the ontology (types, links, their names) instead of table DDL | nothing |
| Check | either | the ontology: is each join a declared link, each value one the property takes? |
| Repair | the check's errors, in words | the check again, up to a fixed number of times |

**Execution accuracy** [[1](https://arxiv.org/abs/2311.07509)]: the share of questions whose query returns the reference answer,

```math
\text{accuracy} = \frac{1}{n} \sum_{i=1}^{n} \mathbf{1}\left[ \text{result}(\hat{q}_i) = \text{result}(q_i^{*}) \right]
```

where $\hat{q}_ i$ = the query the model wrote for question $i$; $q_i^{*}$ = the reference query; results match whatever the order or labels of their columns

- The check uses no language model. It is the type constraint of lesson 02 applied to a query instead of a triple.

---

## Core ideas

_Click a panel to open it; work through them in order._

<details>
<summary><b>① The claim being tested</b></summary>

Sequeda et al. [[1](https://arxiv.org/abs/2311.07509)]: "Using GPT-4 and zero-shot prompting, enterprise natural language questions over enterprise SQL databases achieved 16.7% accuracy. This accuracy increased to 54.2% when a Knowledge Graph representation of the SQL database was used". With the ontology-based query check and repair [[2](https://arxiv.org/abs/2405.11706)], "that new accuracy is 72.55%", with 8% unknown.

Their benchmark is public: an insurance schema (the OMG Property and Casualty model), an OWL ontology, an R2RML mapping from tables to the ontology, and questions with reference SQL and SPARQL.

</details>

<details>
<summary><b>② Why the ontology helps: one question</b></summary>

"How many policies have agents sold by agent id?" From the DDL, the model joined `Agreement_Party_Role` to `Policy` and filtered `Party_Role_Code = 'AGENT'`. The code in the data is `AG`. Nothing in the DDL says so; the mapping does.

From the ontology it wrote `?policy in:soldByAgent ?agent . ?agent in:agentId ?agentId`. The join and the code are inside the link's definition, written once by someone who knew.

Both queries are in `reference/llm_answers.csv`.

</details>

<details>
<summary><b>③ The SPARQL check (insurance)</b></summary>

From [[2](https://arxiv.org/abs/2405.11706)], Section 3.1.1: "If the domain of a property p is a class C, then the subject of any triple using p as a predicate must be a member of class C." `kgqa.check` reads the query's triple patterns, gives each variable the classes its uses imply, and reports two that are unrelated; it also reports properties and classes the ontology does not define.

Implemented: the paper's body rules for domain, range and undefined properties. Not implemented: its rules on the SELECT clause. A `UNION`'s branches are checked separately (a first version did not, and raised false alarms on correct queries; a test now covers it).

</details>

<details>
<summary><b>④ The SQL check (BIRD): an ontology profiled from dirty data</b></summary>

BIRD's databases have no ontology, so `bird.profile` induces one, as lesson 02 induced ranges: tables are types, foreign keys are links, and a text column with at most 25 distinct values gets that value set as its domain. Then, for a generated query:

1. Does it run, and return at least one row? (Ours, a heuristic: a right answer can be empty.)
2. Is each literal compared with a categorical column one of its values?
3. Does each join between two tables follow a declared link?

Errors go back to the model in words, up to twice.

</details>

<details>
<summary><b>⑤ A check has false alarms: measure them</b></summary>

Run on the gold queries, the SQL check flags <!--r:bird_check.false_alarm_share-->2.2%<!--/r--> of them (each one a join of two tables on a shared key that the schema does not declare as a foreign key). The SPARQL check flags <!--r:kg_check.false_alarm_share-->0.0%<!--/r--> of the insurance gold queries.

A repair can also break a right answer. Here: <!--r:bird_check.repaired-->16<!--/r--> questions were sent back, <!--r:bird_check.rescued-->7<!--/r--> went from wrong to right and <!--r:bird_check.broken-->0<!--/r--> from right to wrong.

</details>

<details>
<summary><b>⑥ What differs from the published set-ups</b></summary>

- **Model:** `haiku` through the Claude Code CLI (<!--r:env.llm-->haiku via claude (2.1.325 (Claude Code))<!--/r-->), not GPT-4 in 2023. One answer per question.
- **Engines:** SQLite and rdflib, not data.world. Only questions whose two reference queries run here and return rows are scored: <!--r:sql.n_questions-->31<!--/r-->, with <!--r:sql.left_out-->13<!--/r--> left out.
- **Insurance data is tiny** (a few rows per table), so one question moves accuracy by about three points.
- **BIRD:** three of eleven databases (<!--r:bird_base.n_questions-->186<!--/r--> questions), the dataset's own prompt and schema text.
- The SPARQL prompt is ours; the SQL prompt is the paper's.

</details>

---

## In code

```python
query = query_text(ask(first_prompt, model))             # src/ontologies/llm/bird.py
errors = check(query, ontology, db)                      # deterministic: runs, values, links
while errors and repairs < max_repairs:
    query = query_text(ask(REPAIR.format(first=first_prompt, query=query, errors=errors), model))
    errors = check(query, ontology, db)
```

Config: `conf/base/parameters_llm.yml` → `llm.models`

---

## Results: insurance benchmark (context)

| Arm | Published (GPT-4) [1][[2](https://arxiv.org/abs/2405.11706)] | This repo (Haiku) |
| --- | --- | --- |
| SQL from the DDL | 16.7% | <!--r:sql.accuracy-->64.5%<!--/r--> |
| SPARQL from the ontology | 54.2% | <!--r:kg.accuracy-->96.8%<!--/r--> |
| + check and repair | 72.55%, 8% unknown | <!--r:kg_check.accuracy-->96.8%<!--/r-->, <!--r:kg_check.unknown_share-->0.0%<!--/r--> unknown |

Gap in error rate, SQL → ontology: <!--r:gap.sql.kg-->0.323 (0.148 to 0.497)<!--/r-->, <!--r:verdict.sql.kg-->real<!--/r-->. Ontology → ontology with check: <!--r:gap.kg.kg_check-->0.000 (0.000 to 0.000)<!--/r-->, <!--r:verdict.kg.kg_check-->not distinguishable<!--/r-->: the check found nothing to repair (<!--r:kg_check.repaired-->0<!--/r--> questions sent back).

Verdict against the papers: COMPARABLE. The direction reproduces; the levels do not, and should not be expected to with a model three years newer.

![w:520](figures/04-accuracy.png)

---

## Results: BIRD, dirty databases (check and repair)

| Arm | Accuracy | Sent back | Rescued | Broken |
| --- | --- | --- | --- | --- |
| Published prompt (dataset card, all 500 questions: 59.60 on SQLite [[3](https://huggingface.co/datasets/birdsql/bird_mini_dev)]) | <!--r:bird_base.accuracy-->60.2%<!--/r--> | | | |
| + ontology check and repair | <!--r:bird_check.accuracy-->64.0%<!--/r--> | <!--r:bird_check.repaired-->16<!--/r--> | <!--r:bird_check.rescued-->7<!--/r--> | <!--r:bird_check.broken-->0<!--/r--> |

Gap in error rate, base → check: <!--r:gap.bird_base.bird_check-->0.038 (0.010 to 0.065)<!--/r-->, <!--r:verdict.bird_base.bird_check-->real<!--/r-->.

![w:480](figures/04-gaps.png) ![w:480](figures/04-bird-by-database.png)

---

## In practice

- **Context is the big lever, where an ontology exists.** The mapping carries knowledge the schema does not (which code means agent).
- **The check is cheap insurance.** It costs no model call unless it fires, it explains itself, and its false-alarm rate can be measured before it is trusted.
- **"Unknown" is a feature.** A system that abstains when the check still fails trades a wrong answer for no answer. It never triggered here.
- **What the check cannot see:** a query that is well-typed and answers a different question. Most remaining BIRD errors are of that kind.

---

## Questions to take further

- The insurance check never fired on Haiku's queries. Does it fire on a weaker model's, and does the repair then recover the published gain?
- BIRD's base prompt already carries column notes and evidence. How much accuracy is lost without them, and how much of that does a profiled ontology give back?
- **Not done yet:** an agent given the ontology as tools (`logic.tools`, lesson 03) instead of as prompt text. Does it need fewer repairs?
- The "no rows" rule is a heuristic. What is its false-alarm rate on a benchmark whose right answers are sometimes empty?

---

## Learn more

1. Sequeda, J., Allemang, D. & Jacob, B. (2023). A Benchmark to Understand the Role of Knowledge Graphs on Large Language Model's Accuracy for Question Answering on Enterprise SQL Databases. [arXiv:2311.07509](https://arxiv.org/abs/2311.07509) · [Hub paper page](https://huggingface.co/papers/2311.07509)
2. Allemang, D. & Sequeda, J. (2024). Increasing the LLM Accuracy for Question Answering: Ontologies to the Rescue! [arXiv:2405.11706](https://arxiv.org/abs/2405.11706) · [Hub paper page](https://huggingface.co/papers/2405.11706)
3. BIRD mini-dev dataset card, Hugging Face Hub. [huggingface.co/datasets/birdsql/bird_mini_dev](https://huggingface.co/datasets/birdsql/bird_mini_dev)

_Last reviewed: 2026-11-15_
