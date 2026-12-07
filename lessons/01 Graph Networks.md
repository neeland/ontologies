---
marp: true
theme: default
paginate: true
math: katex
title: "01 · Graph Networks"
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
# 01 · Graph Networks
### A paper's neighbours in the citation graph say more about its subject than its own words do

`kedro run --pipeline graph`

**Reproduces:** Hu et al. (2020) [[2](https://arxiv.org/abs/2005.00687)], Table 6: MLP and GCN on ogbn-arxiv

---

<!-- _class: theory -->

## Theory

**Model: graph convolutional layer** [[1](https://arxiv.org/abs/1609.02907)]

```math
H^{(l+1)} = \sigma\left( \hat{A}\thinspace H^{(l)}\thinspace W^{(l)} \right), \qquad \hat{A} = \tilde{D}^{-1/2} (A + I) \tilde{D}^{-1/2}
```

where $H^{(l)}$ = one row of features per paper at layer $l$; $W^{(l)}$ = the layer's weights; $A$ = the citation matrix made symmetric; $I$ adds each paper to its own neighbourhood; $\tilde{D}$ = the degrees of $A + I$; $\sigma$ = ReLU

- Replace $\hat{A}$ by the identity and this is an ordinary network on each paper alone (the MLP).
- Three layers let a paper see papers up to three citations away.

---

## Core ideas

_Click a panel to open it; work through them in order._

<details>
<summary><b>① The data: papers, citations and a split by time</b></summary>

ogbn-arxiv [[2](https://arxiv.org/abs/2005.00687)]: 169,343 computer-science papers, 1,166,243 citations, a 128-number feature per paper (the mean word embedding of its title and abstract), 40 subject areas. The paper's split: "train on papers published until 2017, validate on those published in 2018, and test on those published since 2019".

A time split is the honest one for anything deployed: tomorrow's rows are not a random sample of yesterday's. Read from the Hugging Face Hub as the OGB release's CSV files.

</details>

<details>
<summary><b>② Message passing in one line</b></summary>

$\displaystyle h_i' = \sigma\Big( \sum_{j \in N(i) \cup \lbrace i \rbrace} \tfrac{1}{\sqrt{d_i d_j}}\thinspace W h_j \Big)$

where $h_j$ = paper $j$'s features; $N(i)$ = the papers $i$ cites or is cited by; $d_i$ = the size of that neighbourhood plus one

Every node averages its neighbours, then transforms. That is all a graph network adds to a neural network, and it is the idea the rest of the course keeps: who you are linked to is information.

</details>

<details>
<summary><b>③ The renormalisation trick</b></summary>

Adding the self-loop before scaling (Eq. 8 of [[1](https://arxiv.org/abs/1609.02907)]) keeps a node's own features and keeps repeated multiplication stable. `gnn.normalised_adjacency` builds it as a sparse matrix; a test checks it is symmetric and that a node with one neighbour keeps weight one half on itself.

</details>

<details>
<summary><b>④ How it is fitted here</b></summary>

From the OGB paper [[2](https://arxiv.org/abs/2005.00687)]: hidden size 256, three layers, dropout 0.5, edges made undirected. Not stated there, so ours: Adam, learning rate 0.01, batch normalisation between layers, 500 full-batch epochs, the test accuracy at the epoch of best validation accuracy, <!--r:gcn.n_runs-->3<!--/r--> seeds (the paper reports 10). Settings: `conf/base/parameters_graph.yml`.

</details>

<details>
<summary><b>⑤ Reading the result: a gap needs its interval</b></summary>

Both models are scored on the same <!--r:gcn.n_test-->48,603<!--/r--> test papers, so their errors pair up paper by paper. The gap is the mean of the paired differences with a 95% interval (`findings.gaps`); it is called real only if the interval excludes zero.

</details>

<details>
<summary><b>⑥ What an untyped graph cannot say</b></summary>

Every edge here means the same thing: "cites". A business has many kinds of edge (owns, bills, treats, reports to), and a model that averages over all of them the same way throws the kind away. Lesson 02 gives edges types; lesson 03 lets a person declare them.

</details>

---

## In code

```python
def forward(self, x, A):                      # src/ontologies/models/gnn.py
    for i, lin in enumerate(self.lin):
        x = lin(x)
        x = x if A is None else A @ x         # the only line that uses the graph
        if i < len(self.bn):
            x = F.dropout(torch.relu(self.bn[i](x)), self.dropout, self.training)
    return x
```

Config: `conf/base/parameters_graph.yml` → `graph.models.gcn`

---

## Results: reconciled to Hu et al. (2020) [[2](https://arxiv.org/abs/2005.00687)], Table 6

| Model | Published test accuracy | This repo | Status |
| --- | --- | --- | --- |
| MLP (no graph) | 55.50 ± 0.23 | <!--r:mlp.test_accuracy-->55.8%<!--/r--> ± <!--r:mlp.test_accuracy_sd-->0.2%<!--/r--> | <!--r:mlp.status-->PASS<!--/r--> |
| **GCN** | 71.74 ± 0.29 | <!--r:gcn.test_accuracy-->71.8%<!--/r--> ± <!--r:gcn.test_accuracy_sd-->0.2%<!--/r--> | <!--r:gcn.status-->PASS<!--/r--> |

Gap in error rate, MLP → GCN: <!--r:gap.mlp.gcn-->0.160 (0.156 to 0.164)<!--/r-->, <!--r:verdict.mlp.gcn-->real<!--/r-->.

![w:480](figures/01-accuracy.png) ![w:480](figures/01-training.png)

---

## In practice

- **Where the graph earns its keep:** when a record's own fields are thin and its relationships are rich (fraud rings, supplier networks, citations).
- **Cost:** the whole graph is in memory at training time (<!--r:gcn.n_edges-->1,166,243<!--/r--> edges here); larger graphs need sampling.
- **Drift:** the test papers are newer than the training papers. The validation year sits between them, which is why model selection uses it.

---

## Questions to take further

- The MLP and the GCN have the same <!--r:gcn.n_params-->110,120<!--/r--> parameters. How much of the GCN's gain survives if citations to papers newer than the paper itself are removed?
- Which subject areas gain most from the graph, and are they the ones with the most within-area citations?

---

## Learn more

1. Kipf, T. N. & Welling, M. (2017). Semi-Supervised Classification with Graph Convolutional Networks. [arXiv:1609.02907](https://arxiv.org/abs/1609.02907) · [Hub paper page](https://huggingface.co/papers/1609.02907)
2. Hu, W., Fey, M., Zitnik, M., Dong, Y., Ren, H., Liu, B., Catasta, M. & Leskovec, J. (2020). Open Graph Benchmark: Datasets for Machine Learning on Graphs. [arXiv:2005.00687](https://arxiv.org/abs/2005.00687) · [Hub paper page](https://huggingface.co/papers/2005.00687)

_Last reviewed: 2026-11-15_
