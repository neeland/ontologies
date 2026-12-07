#!/usr/bin/env python3
"""Freeze the latest reference run into reference/ (committed), the single source of every
number in the lessons, the README and the notebooks' "reference run" columns.

    kedro run                                # the reference setup (conf/base), every pipeline
    python3 scripts/freeze_reference.py      # data/08_reporting -> reference/, then the
                                             # lesson figures (export_figures.py) and every
                                             # number in the lessons and README (fill_results.py)
    python3 scripts/freeze_reference.py llm  # only these report folders (graph kg foundry llm):
                                             # replaces their rows, keeps the others

Refuses to freeze a run that is not the reference setup (a benchmark reports SKIPPED).

  metrics.csv           every metric of every model (metrics.json)
  reconciliation.csv    paper value, this repo's value, tolerance, PASS/FAIL, source
  <pipeline>_findings.csv   which gaps are real; where the published run falls among our seeds
  llm_answers.csv       every question of the llm pipeline: the generated query and its score
  foundry_audit.csv     the migration audit, one row per table mapping
  environment.json      date, commit, device, language model and package versions of the freeze
"""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from datetime import date
from importlib import metadata
from pathlib import Path

import pandas as pd
import yaml

from ontologies.models.kge import device

ROOT = Path(__file__).resolve().parent.parent
REPORT, OUT = ROOT / "data" / "08_reporting", ROOT / "reference"
LLM = yaml.safe_load((ROOT / "conf/base/parameters_llm.yml").read_text())["llm"]
PIPELINES = ["graph", "kg", "foundry", "llm"]  # folders of data/08_reporting
PACKAGES = ["ontologies", "kedro", "torch", "numpy", "pandas", "rdflib", "sqlglot", "scipy"]


def main(pipelines: list[str]) -> int:
    rec, rows = [], []
    for p in pipelines:
        for mfile in sorted((REPORT / p).glob("*/metrics.json")):
            model = mfile.parent.name
            for k, v in json.loads(mfile.read_text()).items():
                rows.append({"pipeline": p, "model": model, "metric": k, "value": v})
            part = pd.read_csv(mfile.parent / "reconciliation.csv")
            if len(part):  # empty when the model has no published benchmark
                rec.append(part.assign(pipeline=p))
    columns = ["pipeline", "model", "metric", "expected", "actual", "difference", "tolerance",
               "status", "source"]  # fmt: skip
    rec = pd.concat(rec, ignore_index=True)[columns] if rec else pd.DataFrame(columns=columns)
    skipped = rec[~rec.status.isin(["PASS", "FAIL"])]  # models without a benchmark have no rows
    if len(skipped):
        print("Not the reference setup, nothing frozen:")
        print(skipped[["pipeline", "model", "metric", "status"]].to_string(index=False))
        return 1
    OUT.mkdir(exist_ok=True)
    for name, new in (("metrics.csv", pd.DataFrame(rows)), ("reconciliation.csv", rec)):
        old = pd.read_csv(OUT / name) if (OUT / name).exists() else new.iloc[:0]
        kept = old[~old.pipeline.isin(pipelines)]  # other pipelines' rows stay as frozen
        frames = [f for f in (kept, new) if len(f)]
        (pd.concat(frames, ignore_index=True) if frames else new).to_csv(OUT / name, index=False)
    for p in pipelines:
        pd.read_csv(REPORT / p / "findings.csv").to_csv(OUT / f"{p}_findings.csv", index=False)
    if "foundry" in pipelines:
        pd.read_csv(REPORT / "foundry" / "audit.csv").to_csv(OUT / "foundry_audit.csv", index=False)
    if "llm" in pipelines:  # every answer of the frozen run, so each number can be audited
        parts = [
            pd.read_parquet(f).assign(model=f.stem)
            for f in sorted((ROOT / "data/07_model_output/llm").glob("*.parquet"))
        ]
        pd.concat(parts, ignore_index=True).to_csv(OUT / "llm_answers.csv", index=False)
    answers = (
        pd.read_csv(OUT / "llm_answers.csv")
        if (OUT / "llm_answers.csv").exists()
        else pd.DataFrame()
    )
    rec = pd.read_csv(OUT / "reconciliation.csv")
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True
    ).stdout.strip()
    backend = os.environ.get("ONT_LLM", "claude")  # as llm/client.py reads them
    llm_model = os.environ.get("ONT_LLM_MODEL", LLM["models"]["sql"]["model"])
    how = {  # what answered: the CLI's version, the hub client's, or the API
        "claude": lambda: subprocess.run(
            ["claude", "--version"], capture_output=True, text=True
        ).stdout.strip(),
        "hf": lambda: f"huggingface_hub {metadata.version('huggingface_hub')}",
    }.get(backend, lambda: "API")()
    env = {
        "frozen": date.today().isoformat(),
        "commit": commit,
        "device": f"{device()} (knowledge-graph embeddings), cpu (graph networks)",
        "llm": f"{llm_model} via {backend} ({how})" if len(answers) else "not run",
        "version": metadata.version("ontologies"),
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "pipelines": sorted(pd.read_csv(OUT / "metrics.csv").pipeline.unique()),
        "packages": {p: metadata.version(p) for p in PACKAGES},
    }
    (OUT / "environment.json").write_text(json.dumps(env, indent=2) + "\n")
    print(rec.status.value_counts().to_string())
    print("frozen to", OUT.relative_to(ROOT))
    sys.path.insert(0, str(ROOT / "scripts"))
    import export_figures
    import fill_results

    export_figures.main(pipelines)
    return fill_results.main()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or PIPELINES))
