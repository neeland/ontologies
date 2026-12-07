---
marp: true
theme: default
paginate: true
math: katex
title: "02 · Knowledge Graphs and Type Constraints"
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
# 02 · Knowledge Graphs and Type Constraints
### Give edges a type, and a schema becomes a prior. It helps where it is right, costs where it is incomplete, and a trained model has already learned much of it

`kedro run --pipeline kg`

**Reproduces:** Dettmers et al. (2018) [[1](https://arxiv.org/abs/1707.01476)], Table 4: DistMult on FB15k-237 (Hits@10 reconciles, MRR does not). The type-constraint comparison has no published number on this setup and is scored against the same test triples.

---

<!-- _class: theory -->

## Theory

**Model: DistMult** (scored as in [[1](https://arxiv.org/abs/1707.01476)])

```math
\text{score}(h, r, t) = \sum_{k} e_h[k]\thinspace w_r[k]\thinspace e_t[k]
```

where $h, t$ = head and tail entities; $r$ = the relation between them; $e$ = an entity's embedding; $w_r$ = the relation's embedding; $k$ runs over the embedding's dimensions

**Type constraint** [[2](https://arxiv.org/abs/1508.02593)]: rank only the entities in the relation's range,

```math
\text{range}(r) = \lbrace t : (h, r, t) \in \text{training triples} \rbrace
```

- A knowledge graph is a graph whose edges have types: (Paris, capital_of, France).
- The range of a relation is the first piece of an ontology: `capital_of` ends at a country.

---

## Core ideas

_Click a panel to open it; work through them in order._

<details>
<summary><b>① Link prediction: complete the triple</b></summary>

Given (h, r, ?), rank every entity as the tail. FB15k-237 has 14,541 Freebase entities and 237 relations; it was built so that a model cannot answer by copying an inverse relation. Read from the Hugging Face Hub.

Metrics: mean reciprocal rank (MRR) and Hits@k of the true tail, filtered (other true tails are removed before ranking), for both directions.

</details>

<details>
<summary><b>② 1-N scoring</b></summary>

One (h, r) pair is scored against every entity in one matrix product, and trained with binary cross-entropy against a vector that is one at every known tail [[1](https://arxiv.org/abs/1707.01476)]. A reciprocal relation $r^{-1}$ per relation turns head prediction into tail prediction.

</details>

<details>
<summary><b>③ How it is fitted here</b></summary>

One point of the grid the paper reports (it does not say which it used for DistMult): embedding size 200, embedding dropout 0.2, batch 128, learning rate 0.003, label smoothing 0.1, Adam. Ours: 100 epochs, the last epoch is evaluated, one seed. Not tuned. Settings: `conf/base/parameters_kg.yml`.

</details>

<details>
<summary><b>④ A schema as a prior</b></summary>

The range of a relation, induced from training triples, keeps on average <!--r:distmult.mean_range_share-->2.2%<!--/r--> of the entities. Ranking inside it cannot rank a film as someone's place of birth.

On the queries whose true answer is inside the range, ranking inside it lifts MRR from <!--r:distmult.mrr_inside-->0.314<!--/r--> to <!--r:distmult.mrr_typed_inside-->0.322<!--/r-->.

This is the local closed-world assumption of Krompaß et al. [[2](https://arxiv.org/abs/1508.02593)]: what has not been seen as a tail of $r$ is assumed not to be one.

</details>

<details>
<summary><b>⑤ The price of a closed world</b></summary>

For <!--r:distmult.outside_share-->16.8%<!--/r--> of test queries the true answer was never seen as a tail of that relation, so the typed ranking cannot return it. Those queries are scored as misses (rank = number of entities), not left out. The plain ranking scores MRR <!--r:distmult.mrr_outside-->0.044<!--/r--> on them: low, but not nothing, and the constraint gives all of it up.

Net, over all queries, the constraint is a small loss here: the gain inside the range does not pay for the answers excluded.

An induced schema is only as complete as the data it was induced from. A declared one (lesson 03) is as complete as the person who wrote it.

</details>

<details>
<summary><b>⑥ Reading the result</b></summary>

Loss per test query is one minus the reciprocal rank. The two rankings are paired query by query over <!--r:distmult.n_queries-->40,932<!--/r--> queries, so the gap has a 95% interval.

</details>

---

## In code

```python
h = F.dropout(E[batch[:, 0]], p) * F.dropout(R[batch[:, 1]], p)     # src/ontologies/models/kge.py
loss = F.binary_cross_entropy_with_logits(h @ E.T, y)               # 1-N: every entity at once

allowed = ranges[r]                                                  # entities seen as a tail of r
typed_rank = 1 + (scores[allowed] > scores[t]).sum() if t in allowed else n_entities
```

Config: `conf/base/parameters_kg.yml` → `kg.models.distmult`

---

## Results: reconciled to Dettmers et al. (2018) [[1](https://arxiv.org/abs/1707.01476)], Table 4

| Metric | Published (DistMult) | This repo | With type constraints |
| --- | --- | --- | --- |
| MRR | .241 | <!--r:distmult.mrr-->0.269<!--/r--> | <!--r:distmult.mrr_typed-->0.268<!--/r--> |
| Hits@10 | .419 | <!--r:distmult.hits10-->0.422<!--/r--> | <!--r:distmult.hits10_typed-->0.418<!--/r--> |
| Hits@1 | .155 (not reconciled) | <!--r:distmult.hits1-->0.193<!--/r--> | <!--r:distmult.hits1_typed-->0.193<!--/r--> |

Status: <!--r:distmult.status-->**FAIL**<!--/r--> (tolerance 0.02, fixed before the run).

Our MRR is above the published one by more than the tolerance, so it is reported as a FAIL: an untuned point of the paper's grid, one seed, 100 epochs. The paper does not state its DistMult settings.

Gap in loss, range only → all entities: <!--r:gap.distmult_typed.distmult-->0.001 (0.001 to 0.002)<!--/r-->, <!--r:verdict.distmult_typed.distmult-->real<!--/r-->. The type constraint makes the ranking slightly worse overall.

| Queries | Share | MRR, all entities | MRR, range only |
| --- | --- | --- | --- |
| True answer inside the range | the rest | <!--r:distmult.mrr_inside-->0.314<!--/r--> | <!--r:distmult.mrr_typed_inside-->0.322<!--/r--> |
| True answer outside the range | <!--r:distmult.outside_share-->16.8%<!--/r--> | <!--r:distmult.mrr_outside-->0.044<!--/r--> | 0 (it cannot be returned) |

![w:480](figures/02-mrr.png) ![w:480](figures/02-gaps.png)

---

## In practice

- **A type constraint helps where the schema is right and is a silent ceiling where it is not.** Measure the share of true answers it excludes before trusting it.
- **A trained model has learned most of the types already.** The constraint's value is largest for a weak scorer, and as a guarantee (a film is never returned as a birthplace), not as average accuracy.
- **The same move works on a language model's output** (lesson 04): reject a query whose join or filter value the schema rules out.
- **Not covered:** class hierarchies, and constraints on combinations of relations.

---

## Questions to take further

- FB15k-237's relation names carry Freebase's declared types (`/film/film/genre`). How do declared domains compare with induced ranges: fewer true answers excluded, or more?
- In a short smoke run (two epochs) the constraint raised MRR several-fold. At what point in training does its gain cross zero?
- Does a model trained with type-aware negatives beat the same model filtered after training?

---

## Learn more

1. Dettmers, T., Minervini, P., Stenetorp, P. & Riedel, S. (2018). Convolutional 2D Knowledge Graph Embeddings. [arXiv:1707.01476](https://arxiv.org/abs/1707.01476) · [Hub paper page](https://huggingface.co/papers/1707.01476)
2. Krompaß, D., Baier, S. & Tresp, V. (2015). Type-Constrained Representation Learning in Knowledge Graphs. [arXiv:1508.02593](https://arxiv.org/abs/1508.02593)

_Last reviewed: 2026-11-15_
