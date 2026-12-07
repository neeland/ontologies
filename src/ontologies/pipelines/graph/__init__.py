"""Graph networks (Kipf & Welling 2017) on ogbn-arxiv (Hu et al. 2020): does knowing who
cites whom help predict a paper's subject area?

kedro run --pipeline graph
kedro run --pipeline graph --namespaces gcn
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from kedro.pipeline import Pipeline, node, pipeline

from ontologies import data, plots
from ontologies.findings import gaps
from ontologies.models import gnn
from ontologies.pipelines.common import model_pipeline, seed_metrics

MODELS = ["mlp", "gcn"]


def evaluate(bundle: dict) -> dict:
    """Test accuracy per seed (at the best validation epoch), then mean and sd over seeds."""
    per_seed = [
        {"test_accuracy": float(c.mean()), "val_accuracy": v}
        for c, v in zip(bundle["correct"], bundle["val_accuracy"])
    ]
    cfg = bundle["config"]
    return {
        **seed_metrics(per_seed, ["test_accuracy", "val_accuracy"]),
        "n_params": cfg["n_params"],
        "n_nodes": cfg["n_nodes"],
        "n_edges": cfg["n_edges"],
        "n_test": len(bundle["correct"][0]),
    }


def figures(history: dict) -> dict:
    return plots.named(
        {"training": plots.curves(history, ["val_accuracy", "test_accuracy"], "Accuracy by epoch")}
    )


def compare(*inputs):
    """Leaderboard, and the finding: is the graph's gain real? Paired over test papers; a
    paper's loss is its error rate over the seeds."""
    metrics, bundles = inputs[: len(MODELS)], inputs[len(MODELS) :]
    table = pd.DataFrame([{"model": n, **m} for n, m in zip(MODELS, metrics)])
    found = gaps({n: 1 - np.mean(b["correct"], 0) for n, b in zip(MODELS, bundles)})
    fig = plots.bars(
        dict(zip(table.model, table.test_accuracy)),
        "test accuracy",
        "ogbn-arxiv: with and without the citation graph",
        errors=dict(zip(table.model, table.test_accuracy_sd)),
    )
    return (
        table,
        found,
        plots.named({"accuracy": fig, "gaps": plots.gaps(found, "Is the graph's gain real?")}),
    )


def create_pipeline(**kwargs) -> Pipeline:
    shared = {"arxiv", "params:graph.training"}
    models = sum(
        (
            model_pipeline(
                "graph",
                "graph",
                m,
                fit=(
                    gnn.fit,
                    ["arxiv", "params:model", "params:graph.training"],
                    ["graph_model", "graph_history"],
                ),
                evaluate=(evaluate, ["graph_model"]),
                figures=(figures, ["graph_history"]),
                shared=shared,
            )
            for m in MODELS
        ),
        Pipeline([]),
    )
    load = node(data.arxiv, "params:graph.source", "arxiv", name="load_arxiv")
    comp = node(
        compare,
        [f"{m}.graph_metrics" for m in MODELS] + [f"{m}.graph_model" for m in MODELS],
        ["graph_leaderboard", "graph_findings", "graph_comparison_figures"],
        name="compare_graph_models",
    )
    return pipeline(pipeline([load]) + models + pipeline([comp]), tags="graph")
