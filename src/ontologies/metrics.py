"""Scoring rules shared by the pipelines."""

from __future__ import annotations

import numpy as np


def explained_variance(h: np.ndarray, h_hat: np.ndarray) -> float:
    """1 - residual variance / total variance, over all coordinates (1 = perfect)."""
    return float(1 - ((h - h_hat) ** 2).sum() / ((h - h.mean(0)) ** 2).sum())


def max_cosine(D: np.ndarray, W: np.ndarray) -> np.ndarray:
    """For each true feature direction (column of W), the largest |cosine| to any dictionary
    direction (column of D). 1 = that feature has its own dictionary direction."""
    unit = lambda a: a / np.maximum(np.linalg.norm(a, axis=0), 1e-12)  # noqa: E731
    return np.abs(unit(W).T @ unit(D)).max(1)


def mcc(D: np.ndarray, W: np.ndarray) -> float:
    """Mean max cosine similarity: `max_cosine` averaged over the true features."""
    return float(max_cosine(D, W).mean())


def mean_sd(values: list[float]) -> tuple[float, float]:
    """Mean and sample sd over seeds (sd 0 for a single run)."""
    v = np.asarray(values, dtype=float)
    return float(v.mean()), float(v.std(ddof=1)) if len(v) > 1 else 0.0


def to_mlflow(metrics: dict[str, float]) -> dict[str, dict]:
    """Shape a flat metric dict for kedro-mlflow's MlflowMetricsHistoryDataset."""
    return {k: {"value": float(v), "step": 0} for k, v in metrics.items() if v is not None}
