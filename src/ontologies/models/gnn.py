"""Graph convolutional network (Kipf & Welling 2017, arXiv:1609.02907) and its
no-graph baseline, on ogbn-arxiv (Hu et al. 2020, arXiv:2005.00687, Table 6).

One layer mixes each paper's features with those of the papers it cites or is cited by:

    H' = ReLU( A_hat H W ),   A_hat = D~^-1/2 (A + I) D~^-1/2

`use_graph: false` replaces A_hat by the identity: the same network without the citations,
the paper's MLP row.

As in the OGB paper (Section 4, "All models are trained with a fixed hidden dimensionality
of 256, a fixed number of two or three layers, and a tuned dropout ratio in {0.0, 0.5}"; the
directed graph "is converted to an undirected one"): hidden size 256, three layers,
dropout 0.5, undirected edges, the time-based split.

Deviations from the paper:
- The paper does not state the optimiser, learning rate, number of epochs or normalisation
  layers. Ours: Adam, learning rate 0.01, batch normalisation between layers, a fixed
  number of full-batch epochs, and the test accuracy at the epoch of best validation
  accuracy (`conf/base/parameters_graph.yml`).
- Fewer seeds than the paper's ten (`n_runs`).
"""

from __future__ import annotations

import numpy as np
import torch
import torch.nn.functional as F  # noqa: N812


def normalised_adjacency(edges: np.ndarray, n: int) -> torch.Tensor:
    """The renormalisation trick (Kipf & Welling, Eq. 8) as a sparse matrix: make the edges
    undirected, add self-loops, scale by the square roots of the degrees."""
    loops = np.arange(n)
    src = np.concatenate([edges[:, 0], edges[:, 1], loops])
    dst = np.concatenate([edges[:, 1], edges[:, 0], loops])
    pairs = np.unique(np.stack([src, dst]), axis=1)  # a citation in both directions counts once
    i, j = torch.as_tensor(pairs)
    d = torch.bincount(i, minlength=n).float().rsqrt()
    return (
        torch.sparse_coo_tensor(torch.stack([i, j]), d[i] * d[j], (n, n)).coalesce().to_sparse_csr()
    )


class Net(torch.nn.Module):
    """Linear layers with batch normalisation, ReLU and dropout between them. `A` is the
    normalised adjacency (GCN) or None (MLP)."""

    def __init__(self, sizes: list[int], dropout: float):
        super().__init__()
        self.lin = torch.nn.ModuleList(torch.nn.Linear(a, b) for a, b in zip(sizes, sizes[1:]))
        self.bn = torch.nn.ModuleList(torch.nn.BatchNorm1d(b) for b in sizes[1:-1])
        self.dropout = dropout

    def forward(self, x: torch.Tensor, A: torch.Tensor | None) -> torch.Tensor:
        for i, lin in enumerate(self.lin):
            x = lin(x)
            x = x if A is None else A @ x
            if i < len(self.bn):
                x = F.dropout(torch.relu(self.bn[i](x)), self.dropout, self.training)
        return x


def fit_one(X, y, A, idx: dict, cfg: dict, seed: int) -> dict:
    """One seed: full-batch training; keeps the test predictions of the best validation epoch."""
    torch.manual_seed(seed)
    net = Net(
        [X.shape[1], *[cfg["hidden"]] * (cfg["layers"] - 1), int(y.max()) + 1], cfg["dropout"]
    )
    opt = torch.optim.Adam(net.parameters(), lr=cfg["lr"])
    best, correct, curve = -1.0, None, []
    for epoch in range(cfg["epochs"]):
        net.train()
        opt.zero_grad()
        loss = F.cross_entropy(net(X, A)[idx["train"]], y[idx["train"]])
        loss.backward()
        opt.step()
        if epoch % cfg["eval_every"] == 0 or epoch == cfg["epochs"] - 1:
            net.eval()
            with torch.no_grad():
                hit = net(X, A).argmax(1) == y
            val = float(hit[idx["valid"]].float().mean())
            curve.append(
                {
                    "epoch": epoch,
                    "train_loss": loss.item(),
                    "val_accuracy": val,
                    "test_accuracy": float(hit[idx["test"]].float().mean()),
                }
            )
            if val > best:
                best, correct = val, hit[idx["test"]].numpy()
    return {
        "correct": correct,
        "val_accuracy": best,
        "curve": curve,
        "n_params": sum(p.numel() for p in net.parameters()),
    }


def fit(data: dict, model: dict, training: dict) -> tuple[dict, dict]:
    """`n_runs` seeds on the fixed time-based split. Every model is scored on the same test
    papers, so their per-paper errors can be paired (`findings.gaps`)."""
    n = training.get("max_nodes") or len(data["y"])  # smoke runs keep the first papers only
    keep = (data["edges"] < n).all(1)
    X, y = torch.tensor(data["X"][:n]), torch.tensor(data["y"][:n])
    idx = {s: torch.as_tensor(data[s][data[s] < n]) for s in ("train", "valid", "test")}
    A = normalised_adjacency(data["edges"][keep], n) if model["use_graph"] else None
    runs = [
        fit_one(X, y, A, idx, {**training, **model}, model["seed"] + i)
        for i in range(training["n_runs"])
    ]
    bundle = {
        "correct": [r["correct"] for r in runs],
        "val_accuracy": [r["val_accuracy"] for r in runs],
        "config": {
            **model,
            "n_params": runs[0]["n_params"],
            "n_nodes": n,
            "n_edges": int(keep.sum()),
        },
    }
    return bundle, {"runs": [r["curve"] for r in runs]}
