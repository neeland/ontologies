"""Knowledge graphs: typed edges (DistMult on FB15k-237, after Dettmers et al. 2018), and
what a schema's type constraints add (Krompass et al. 2015).

kedro run --pipeline kg
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from kedro.pipeline import Pipeline, node, pipeline

from ontologies import data, plots
from ontologies.findings import gaps
from ontologies.models import kge
from ontologies.pipelines.common import model_pipeline

MODELS = ["distmult"]


def rank(bundle: dict, kg: dict, analysis: dict) -> dict:
    """Filtered rank of the truth for every test query, both directions: over all entities
    (`plain`) and over each relation's induced range only (`typed`)."""
    r = kge.ranks(bundle, {**kg, "test": kg["test"][: analysis.get("max_test") or None]}, "test")
    return {k: v.tolist() for k, v in r.items()}


def evaluate(bundle: dict, kg: dict, ranks: dict) -> dict:
    """MRR and Hits@k of both rankings (`*_typed` = range only). `outside_share`: true
    answers the range excludes, the cost of a closed world. `mrr_inside` and
    `mrr_typed_inside`: both rankings on the queries whose answer the range allows (what the
    constraint gains when the schema is right); `mrr_outside`: what the plain ranking scores on
    the rest (what the constraint gives up). `mean_range_share`: how much of
    the entity set an average relation's range keeps."""
    r = {k: np.array(v) for k, v in ranks.items()}
    m = {**kge.summary(r["plain"]), **{f"{k}_typed": v for k, v in kge.summary(r["typed"]).items()}}
    sizes = [len(v) for v in kge.type_constraints(kg["train"], len(kg["relations"])).values()]
    inside = ~r["outside"].astype(bool)  # queries whose true answer the range allows
    m.update(
        outside_share=float(r["outside"].mean()),
        mrr_inside=float((1 / r["plain"][inside]).mean()),
        mrr_typed_inside=float((1 / r["typed"][inside]).mean()),
        mrr_outside=float((1 / r["plain"][~inside]).mean()),
        n_queries=len(r["plain"]),
        mean_range_share=float(sum(sizes) / len(sizes) / len(kg["entities"])),
        n_params=bundle["config"]["n_params"],
        n_runs=1,
    )
    return m


def figures(history: dict) -> dict:
    return plots.named(
        {"training": plots.curves(history, ["train_loss"], "1-N binary cross-entropy")}
    )


def compare(metrics: dict, ranks: dict):
    """The finding: does restricting candidates to a relation's range rank the truth higher?
    Loss per test query = 1 - reciprocal rank, paired between the two rankings."""
    table = pd.DataFrame([{"model": "distmult", **metrics}])
    found = gaps(
        {
            "distmult": 1 - 1 / np.array(ranks["plain"]),
            "distmult_typed": 1 - 1 / np.array(ranks["typed"]),
        }
    )
    fig = plots.bars(
        {"all entities": metrics["mrr"], "range only": metrics["mrr_typed"]},
        "filtered MRR",
        "FB15k-237: candidates with and without type constraints",
    )
    return (
        table,
        found,
        plots.named({"mrr": fig, "gaps": plots.gaps(found, "Is the schema's gain real?")}),
    )


def create_pipeline(**kwargs) -> Pipeline:
    shared = {"fb15k237", "kg_ranks", "params:kg.training"}
    models = sum(
        (
            model_pipeline(
                "kg",
                "kg",
                m,
                fit=(
                    kge.fit,
                    ["fb15k237", "params:model", "params:kg.training"],
                    ["kg_model", "kg_history"],
                ),
                evaluate=(evaluate, ["kg_model", "fb15k237", "kg_ranks"]),
                figures=(figures, ["kg_history"]),
                shared=shared,
            )
            for m in MODELS
        ),
        Pipeline([]),
    )
    load = node(data.fb15k237, "params:kg.source", "fb15k237", name="load_fb15k237")
    ranks = node(
        rank,
        ["distmult.kg_model", "fb15k237", "params:kg.analysis"],
        "kg_ranks",
        name="rank_test_queries",
    )
    comp = node(
        compare,
        ["distmult.kg_metrics", "kg_ranks"],
        ["kg_leaderboard", "kg_findings", "kg_comparison_figures"],
        name="compare_kg_models",
    )
    return pipeline(pipeline([load]) + models + pipeline([ranks, comp]), tags="kg")
