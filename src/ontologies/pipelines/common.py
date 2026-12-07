"""The shape every model pipeline shares, in one place.

    <ns>.fit -> <ns>.evaluate -> <ns>.figures
                      \\-> <ns>.reconcile (published value vs ours: PASS / FAIL)

`model_pipeline` wires those four nodes for one namespace; the domain modules only supply
the functions. Dataset names are `<ns>.<prefix>_<what>` and resolve through the factories in
`conf/base/catalog.yml`, so a new model needs no catalog entry.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import partial

import pandas as pd
from kedro.pipeline import Pipeline, node, pipeline

from ontologies.benchmarks import reconcile as _reconcile
from ontologies.metrics import mean_sd, to_mlflow


def seed_metrics(per_seed: list[dict], keys: list[str]) -> dict:
    """Mean and `_sd` over seeds for each key, plus `n_runs`: what `reconcile` reads."""
    out = {"n_runs": len(per_seed)}
    for k in keys:
        out[k], out[f"{k}_sd"] = mean_sd([s[k] for s in per_seed])
    return out


def with_mlflow(evaluate: Callable) -> Callable:
    """Wrap an evaluate function so it also returns the MLflow-shaped copy of its metrics."""

    def node_fn(*args):
        m = evaluate(*args)
        return m, to_mlflow({k: v for k, v in m.items() if isinstance(v, (int, float))})

    node_fn.__name__ = evaluate.__name__
    return node_fn


def reconcile(metrics: dict, benchmark: dict | None, reference: bool, name: str) -> pd.DataFrame:
    return _reconcile(metrics, benchmark, reference, name)


def model_pipeline(
    domain: str,  # parameter block: <domain>.models.<name>, benchmarks.<domain>.<name>
    prefix: str,  # dataset prefix: <ns>.<prefix>_model, _metrics, ...
    name: str,  # the namespace
    fit: tuple[Callable, list[str], list[str] | str],  # (function, inputs, outputs)
    evaluate: tuple[Callable, list[str]],  # (function -> metrics dict, inputs)
    figures: tuple[Callable, list[str]],  # (function -> {name: Figure}, inputs)
    shared: set[str],  # datasets and parameters that are not namespaced
) -> Pipeline:
    template = pipeline(
        [
            node(*fit, name="fit"),
            node(
                with_mlflow(evaluate[0]),
                evaluate[1],
                [f"{prefix}_metrics", f"{prefix}_metrics_mlflow"],
                name="evaluate",
            ),
            node(figures[0], figures[1], f"{prefix}_figures", name="figures"),
            node(
                partial(reconcile, name=name),
                [f"{prefix}_metrics", "params:benchmark", "params:reference_setup"],
                f"{prefix}_reconciliation",
                name="reconcile",
            ),
        ]
    )
    return pipeline(
        template,
        namespace=name,
        inputs={s for s in shared if not s.startswith("params:")},
        parameters={
            "params:model": f"params:{domain}.models.{name}",
            "params:benchmark": f"params:benchmarks.{domain}.{name}",
            "params:reference_setup": "params:reference_setup",
            **{s: s for s in shared if s.startswith("params:")},
        },
    )
