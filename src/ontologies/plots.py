"""Small matplotlib helpers shared by the pipelines. Figures are saved by Kedro (a dict of
name -> Figure) and logged to MLflow by `MlflowFigureHook`."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

INK, ACCENT, MUTED = "#1f2933", "#2f6f9f", "#9aa5b1"


def named(figs: dict) -> dict:
    """Kedro's MatplotlibDataset wants file names: add .png and close the figures."""
    for f in figs.values():
        plt.close(f)
    return {f"{k}.png": f for k, f in figs.items()}


def bars(
    values: dict,
    ylabel: str,
    title: str,
    errors: dict | None = None,
    line: float | None = None,
    line_label: str = "",
) -> plt.Figure:
    """One bar per name, with optional error bars and a reference line (a published value)."""
    fig, ax = plt.subplots(figsize=(6, 3.6))
    names = list(values)
    ax.bar(
        names,
        [values[n] for n in names],
        yerr=[errors[n] for n in names] if errors else None,
        color=ACCENT,
        capsize=4,
    )
    if line is not None:
        ax.axhline(line, color=INK, ls="--", lw=1, label=line_label)
        ax.legend(frameon=False)
    ax.set(ylabel=ylabel, title=title)
    ax.tick_params(axis="x", rotation=20)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig


def curves(history: dict, keys: list[str], title: str) -> plt.Figure:
    """Per-epoch curves of the first run."""
    fig, ax = plt.subplots(figsize=(6, 3.6))
    run = pd.DataFrame(history["runs"][0])
    for k in keys:
        ax.plot(run.epoch, run[k], label=k)
    ax.set(xlabel="epoch", title=title)
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig


def stacked(
    table: pd.DataFrame, index: str, columns: list[str], title: str, ylabel: str
) -> plt.Figure:
    """Stacked bars: one bar per row of `table`, one segment per column."""
    fig, ax = plt.subplots(figsize=(6, 3.6))
    table.set_index(index)[columns].plot.bar(
        stacked=True, ax=ax, color=[ACCENT, "#d9822b", "#c23030", MUTED][: len(columns)]
    )
    ax.set(title=title, ylabel=ylabel, xlabel="")
    ax.tick_params(axis="x", rotation=20)
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig


def gaps(table: pd.DataFrame, title: str) -> plt.Figure:
    """Each pair's gap with its 95% interval; an interval that crosses 0 is not a real gap."""
    fig, ax = plt.subplots(figsize=(6, 0.6 * len(table) + 1.6))
    labels = [f"{r.worse} → {r.better}" for r in table.itertuples()]
    ax.errorbar(
        table.gap,
        labels,
        xerr=[table.gap - table.ci_low, table.ci_high - table.gap],
        fmt="o",
        color=ACCENT,
        capsize=4,
    )
    ax.axvline(0, color=INK, lw=1)
    ax.set(title=title, xlabel="gap in loss (worse minus better), 95% interval")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig
