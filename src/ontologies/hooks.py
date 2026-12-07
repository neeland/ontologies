"""Tracking hooks. `MlflowFigureHook`: every figure dict a node saves goes to MLflow
(kedro-mlflow starts the run and logs parameters and metrics). `AuditHook`: seconds and
output sizes of every pipeline step."""

from __future__ import annotations

import logging
import time
from pathlib import Path

import mlflow
import numpy as np
import pandas as pd
from kedro.framework.hooks import hook_impl
from matplotlib.figure import Figure

log = logging.getLogger(__name__)


class MlflowFigureHook:
    @hook_impl
    def after_dataset_saved(self, dataset_name: str, data, node) -> None:
        if not isinstance(data, dict) or mlflow.active_run() is None:
            return
        for key, fig in data.items():
            if isinstance(fig, Figure):
                mlflow.log_figure(fig, f"figures/{dataset_name}/{key}")


def _size(value) -> int:
    """Rows of a table or array; seeds of a model bundle or history (`weights` / `runs`);
    total rows over the arrays of any other dict; else 1."""
    if isinstance(value, (pd.DataFrame, np.ndarray, list)):
        return len(value)
    if isinstance(value, dict):
        for key in ("weights", "runs"):
            if isinstance(value.get(key), list):
                return len(value[key])
        arrays = [v for v in value.values() if isinstance(v, (np.ndarray, pd.DataFrame))]
        return sum(len(v) for v in arrays) if arrays else len(value)
    return 1


class AuditHook:
    """Audit trail between pipeline steps: for every node, its run time and the size of each
    output (rows of tables and arrays). Written to `data/08_reporting/audit.csv` after the run
    and, per node, to MLflow (`audit/<node>/seconds`), so a step that silently drops rows or
    slows down is visible."""

    def __init__(self, path: str = "data/08_reporting/audit.csv"):
        self.path, self.rows, self.t0 = Path(path), [], {}

    @hook_impl
    def before_node_run(self, node) -> None:
        self.t0[node.name] = time.perf_counter()

    @hook_impl
    def after_node_run(self, node, outputs: dict) -> None:
        seconds = time.perf_counter() - self.t0.pop(node.name, time.perf_counter())
        sizes = {k: _size(v) for k, v in outputs.items()}
        detail = "; ".join(f"{k}={v}" for k, v in sizes.items())
        self.rows.append(
            {
                "node": node.name,
                "seconds": round(seconds, 3),
                "outputs": len(outputs),
                "rows_out": sum(sizes.values()),
                "detail": detail,
            }
        )
        if mlflow.active_run() is not None:
            mlflow.log_metric(f"audit/{node.name}/seconds", seconds)

    @hook_impl
    def after_pipeline_run(self) -> None:
        if self.rows:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            pd.DataFrame(self.rows).to_csv(self.path, index=False)
            log.info(
                "Audit: %s steps, %.1f s -> %s",
                len(self.rows),
                sum(r["seconds"] for r in self.rows),
                self.path,
            )
        self.rows = []
