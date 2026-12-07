"""Knowledge-graph embeddings on FB15k-237, and what a schema adds to them.

DistMult (Yang et al. 2015) scores a triple (h, r, t) with a diagonal bilinear form:

    score(h, r, t) = sum_k  e_h[k] * w_r[k] * e_t[k]

Trained as Dettmers et al. (2018, arXiv:1707.01476) train their DistMult row of
Table 4: 1-N scoring (one (h, r) pair against every entity at once), binary cross-entropy
with label smoothing, Adam, dropout on the embeddings, and a reciprocal relation r^-1 for
every r so that head prediction is tail prediction of (t, r^-1, ?).

Deviations from the paper:
- The paper reports a grid (embedding size 100 or 200, batch 64 to 256, learning rate 0.001
  or 0.003, label smoothing 0 to 0.3, embedding dropout 0 to 0.2) but not the values chosen
  for DistMult. Ours are one point of that grid (`conf/base/parameters_kg.yml`), not tuned.
- A fixed number of epochs; the model of the last epoch is evaluated (no model selection).

`type_constraints` is the schema part (Krompass, Baier & Tresp 2015, the local closed-world
assumption): the range of a relation is the set of entities seen as its tail in training.
Filtering candidates to that range is what an ontology's link types (from, to) do.
"""

from __future__ import annotations

import os
from collections import defaultdict

import numpy as np
import torch
import torch.nn.functional as F  # noqa: N812


def device() -> torch.device:
    """`ONT_DEVICE` if set, else CUDA, else Apple MPS, else the CPU."""
    if os.environ.get("ONT_DEVICE"):
        return torch.device(os.environ["ONT_DEVICE"])
    if torch.cuda.is_available():
        return torch.device("cuda")
    return torch.device("mps" if torch.backends.mps.is_available() else "cpu")


def with_reciprocals(triples: np.ndarray, n_rel: int) -> np.ndarray:
    """(h, r, t) plus (t, r + n_rel, h): every query becomes "predict the tail"."""
    inv = np.stack([triples[:, 2], triples[:, 1] + n_rel, triples[:, 0]], 1)
    return np.concatenate([triples, inv])


def tails(triples: np.ndarray) -> dict[tuple[int, int], list[int]]:
    """Known tails of every (head, relation) pair: training labels and the ranking filter."""
    out = defaultdict(list)
    for h, r, t in triples:
        out[(int(h), int(r))].append(int(t))
    return out


def fit(data: dict, model: dict, training: dict) -> tuple[dict, dict]:
    """Train entity and relation embeddings; returns the weights and the loss curve."""
    torch.manual_seed(model["seed"])
    dev = device()
    n_ent, n_rel = len(data["entities"]), len(data["relations"])
    train = with_reciprocals(data["train"][: training.get("max_triples") or None], n_rel)
    known = tails(train)
    pairs = np.array(list(known))
    counts = np.array([len(known[tuple(p)]) for p in pairs])  # labels in CSR form: the tails of
    starts = np.concatenate([[0], counts.cumsum()])  # pair i are flat[starts[i] : starts[i + 1]]
    flat = np.concatenate([known[tuple(p)] for p in pairs])
    E = torch.nn.Parameter(torch.empty(n_ent, model["dim"], device=dev))
    R = torch.nn.Parameter(torch.empty(2 * n_rel, model["dim"], device=dev))
    for W in (E, R):
        torch.nn.init.xavier_normal_(W)
    opt = torch.optim.Adam([E, R], lr=training["lr"])
    rng, curve = np.random.default_rng(model["seed"]), []
    for epoch in range(training["epochs"]):
        total, order = 0.0, rng.permutation(len(pairs))
        for i in range(0, len(order), training["batch_size"]):
            sel = order[i : i + training["batch_size"]]
            batch = pairs[sel]
            rows = np.repeat(np.arange(len(sel)), counts[sel])
            cols = np.concatenate([flat[starts[j] : starts[j + 1]] for j in sel])
            y = torch.zeros(len(sel), n_ent, device=dev)
            y[torch.as_tensor(rows, device=dev), torch.as_tensor(cols, device=dev)] = 1.0
            y = (1 - training["label_smoothing"]) * y + training["label_smoothing"] / n_ent
            h = F.dropout(E[batch[:, 0]], model["dropout"]) * F.dropout(
                R[batch[:, 1]], model["dropout"]
            )
            loss = F.binary_cross_entropy_with_logits(h @ E.T, y)
            opt.zero_grad()
            loss.backward()
            opt.step()
            total += loss.item() * len(batch)
        curve.append({"epoch": epoch, "train_loss": total / len(pairs)})
    bundle = {
        "E": E.detach().cpu().numpy(),
        "R": R.detach().cpu().numpy(),
        "config": {**model, "n_params": E.numel() + R.numel(), "device": str(dev)},
    }
    return bundle, {"runs": [curve]}


def type_constraints(train: np.ndarray, n_rel: int) -> dict[int, np.ndarray]:
    """Range of every relation (and reciprocal): the entities seen as its tail in training."""
    seen = defaultdict(set)
    for _, r, t in with_reciprocals(train, n_rel):
        seen[int(r)].add(int(t))
    return {r: np.fromiter(v, int) for r, v in seen.items()}


def ranks(bundle: dict, data: dict, split: str, batch: int = 512) -> dict[str, np.ndarray]:
    """Filtered rank of the true tail for every test query (both directions): `plain` over
    all entities, `typed` over the relation's range only. A true tail outside the range
    cannot be returned by the typed model: its rank is the number of entities (a miss)."""
    n_ent, n_rel = len(data["entities"]), len(data["relations"])
    every = with_reciprocals(np.concatenate([data["train"], data["valid"], data["test"]]), n_rel)
    known, ranges = tails(every), type_constraints(data["train"], n_rel)
    queries = with_reciprocals(data[split], n_rel)
    E, R = torch.as_tensor(bundle["E"]), torch.as_tensor(bundle["R"])
    plain, typed, outside = [], [], []
    for i in range(0, len(queries), batch):
        q = queries[i : i + batch]
        scores = ((E[q[:, 0]] * R[q[:, 1]]) @ E.T).numpy()
        for j, (h, r, t) in enumerate(q):
            s, target = scores[j], scores[j, t]
            s[known[(int(h), int(r))]] = -np.inf  # filtered setting: other true tails removed
            plain.append(1 + int((s > target).sum()))
            allowed = ranges.get(int(r), np.empty(0, int))
            inside = bool((allowed == t).any())
            outside.append(not inside)
            typed.append(1 + int((s[allowed] > target).sum()) if inside else n_ent)
    return {"plain": np.array(plain), "typed": np.array(typed), "outside": np.array(outside)}


def summary(rank: np.ndarray) -> dict:
    """Mean reciprocal rank and Hits@k of a rank vector."""
    return {
        "mrr": float((1 / rank).mean()),
        **{f"hits{k}": float((rank <= k).mean()) for k in (1, 3, 10)},
    }
