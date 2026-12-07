"""Run and inspect the Kedro pipelines from a notebook (local, container or cloud).

    from ontologies.notebook import run, leaderboard, reconciliation, findings, show
    run("toy", params={"toy.training.steps": 2000})
    reconciliation("toy")      # paper | this run | PASS / FAIL
    findings("sae")            # which gaps are real
    show("toy", "sparse")      # the figures of one model

Each call opens a fresh KedroSession (a session can only run once), so notebooks can re-run
with different parameters. Every run is tracked in MLflow like `kedro run`. `SUP_ENV=smoke`
makes every notebook run small and fast (used by CI).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
from kedro.framework.session import KedroSession
from kedro.framework.startup import bootstrap_project

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "data" / "08_reporting"
FOLDER = {"toy": "toy", "sae": "sae", "probing": "probe", "transformer": "tx"}  # report folders


def run(pipeline: str, params: dict | None = None, env: str | None = None) -> None:
    """Run a pipeline, optionally with parameter overrides (dotted keys)."""
    os.chdir(ROOT)
    bootstrap_project(ROOT)
    env = env or os.environ.get("SUP_ENV", "local")
    with KedroSession.create(project_path=ROOT, env=env, runtime_params=params or {}) as s:
        s.run(pipeline_name=pipeline)


def leaderboard(pipeline: str) -> pd.DataFrame:
    """Every model of the pipeline side by side (this run)."""
    return pd.read_csv(REPORT / FOLDER[pipeline] / "leaderboard.csv")


def reconciliation(pipeline: str) -> pd.DataFrame:
    """Published value, this run's value, tolerance and PASS / FAIL for each benchmarked
    metric (SKIPPED away from the reference setup, e.g. in smoke runs)."""
    parts = [
        pd.read_csv(f) for f in sorted((REPORT / FOLDER[pipeline]).glob("*/reconciliation.csv"))
    ]
    parts = [p for p in parts if len(p)]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def findings(pipeline: str, reference: bool = False) -> pd.DataFrame:
    """The pipeline's findings table: this run, or the frozen reference run."""
    name = f"{FOLDER[pipeline]}_findings.csv"
    path = ROOT / "reference" / name if reference else REPORT / FOLDER[pipeline] / "findings.csv"
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def metrics(pipeline: str, model: str) -> dict:
    return json.loads((REPORT / FOLDER[pipeline] / model / "metrics.json").read_text())


def audit() -> pd.DataFrame:
    """Seconds and output sizes of every step of the last run (`AuditHook`)."""
    return pd.read_csv(REPORT / "audit.csv")


def show(pipeline: str, model: str | None = None, width: int = 520) -> None:
    """Display the figures of one model, or the pipeline's comparison figures."""
    from IPython.display import Image, display

    folder = REPORT / FOLDER[pipeline] / (f"{model}/figures" if model else "comparison")
    for png in sorted(folder.glob("*.png")):
        display(Image(filename=str(png), width=width))
