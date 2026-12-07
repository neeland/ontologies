#!/usr/bin/env python3
"""Publish the frozen reference run (`reference/`) as a Hugging Face Hub dataset.

On the Hub the run gets a browsable table per file (the Dataset Viewer), and every paper it
reconciles against is cited by arXiv id in the card, so the Hub lists the run on each
paper's hf.co/papers page next to the paper's data and models.

The card is built from the files themselves: the package version, date and language model
from `environment.json`, every pinned dataset revision from `conf/base/parameters_*.yml`,
PASS/FAIL counts from `reconciliation.csv`, and the papers from `Papers and Data.md`.

    python3 scripts/publish_reference.py                     # dry run: write the card to
                                                             # data/hub_reference/README.md
    python3 scripts/publish_reference.py --push OWNER/NAME --license cc-by-sa-4.0
                                                             # create the repo (private) and
                                                             # upload reference/ and the card

Pushing publishes: it needs `HF_TOKEN` with write access (`scripts/login.sh hf`), and the
repo is created private; make it public on the Hub once the card has been read. There is no
default licence: `llm_answers.csv` holds queries over BIRD (CC BY-SA 4.0), so choose one
that respects the sources' terms in `Papers and Data.md`.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hf_sources  # noqa: E402  (the pins and the arXiv ids, read the same way)

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "reference"
OUT = ROOT / "data" / "hub_reference"


def card(license_id: str | None) -> str:
    env = json.loads((REF / "environment.json").read_text())
    rec = pd.read_csv(REF / "reconciliation.csv")
    papers = dict.fromkeys(hf_sources.ARXIV.findall((ROOT / "Papers and Data.md").read_text()))
    tables = sorted(p.name for p in REF.glob("*.csv"))
    configs = "\n".join(
        f"  - config_name: {Path(t).stem}\n    data_files: {t}" for t in tables
    )  # one viewer table per file
    pins = "\n".join(
        f"| [`{repo}`](https://huggingface.co/datasets/{repo}) | `{rev[:8]}` | {', '.join(sorted(set(w)))} |"
        for (repo, rev), w in hf_sources.pins().items()
    )
    status = ", ".join(f"{n} {s}" for s, n in rec.status.value_counts().items())
    verdicts = "\n".join(
        f"| {r.pipeline}.{r.model} | {r.metric} | {r.expected:g} | {r.actual:.4g} | {r.status} |"
        for r in rec.itertuples()
    )
    return f"""---
pretty_name: Ontologies reference run {env["version"]}
{f"license: {license_id}" if license_id else "# license: choose one before pushing (see scripts/publish_reference.py)"}
tags: [ontology, knowledge-graph, graph-neural-network, text-to-sql, sparql, benchmark, reproducibility]
configs:
{configs}
---

# Ontologies: the frozen reference run

Every number in the lessons of the `ontologies` learning repo comes from these files: what
an ontology adds to a graph, to a language-model application and to a data migration, each
model checked against a named paper's published result.

| | |
| --- | --- |
| Package version | `{env["version"]}` |
| Frozen | {env["frozen"]} (commit `{env["commit"] or "uncommitted"}`) |
| Language model | {env["llm"]} |
| Pipelines | {", ".join(env["pipelines"])} |
| Reconciliation | {status} |

## Published results reconciled

| Model | Metric | Published | This run | Verdict |
| --- | --- | --- | --- | --- |
{verdicts}

Sources (table and row of each value) are in `reconciliation.csv`. A language model's answers
are not deterministic: `llm_answers.csv` holds every generated query of this run.

## Data, pinned

| Hub dataset | Revision | Pinned in |
| --- | --- | --- |
{pins}

## Papers

{chr(10).join(f"- arXiv:{p} ([paper page](https://huggingface.co/papers/{p}))" for p in papers)}
"""


def main(argv: list[str]) -> int:
    get = lambda flag: argv[argv.index(flag) + 1] if flag in argv else None  # noqa: E731
    repo, license_id = get("--push"), get("--license")
    if repo and not license_id:
        print("--push needs --license (see the docstring): nothing published")
        return 2
    if repo and not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        print(f"not a Hub repo id: {repo!r}")
        return 2
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(REF, OUT, ignore=shutil.ignore_patterns("README.md"))
    (OUT / "README.md").write_text(card(license_id), encoding="utf-8")
    print("card written to", (OUT / "README.md").relative_to(ROOT))
    if not repo:
        return 0
    from huggingface_hub import HfApi

    api = HfApi()
    api.create_repo(repo, repo_type="dataset", private=True, exist_ok=True)
    info = api.upload_folder(
        repo_id=repo,
        repo_type="dataset",
        folder_path=OUT,
        commit_message=f"Reference run {json.loads((REF / 'environment.json').read_text())['version']}",
    )
    print("published (private):", info.commit_url)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
