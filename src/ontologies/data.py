"""Public data, fetched once into `data/01_raw/` (never committed) at a pinned revision.

Every source is public and small. Each loader names where the data comes from and the exact
revision, so a reference run can be repeated. Nothing here unpickles a download: the files
are text (TSV, CSV, SQL, TOML, Turtle, JSON).

    arxiv()       Hub: ogbn-arxiv, 169,343 papers and 1,166,243 citations, split by year
    fb15k237()    Hub: FB15k-237, 14,541 Freebase entities and 237 relations
    bird()        Hub: BIRD mini-dev questions and its real, dirty SQLite databases
    acme()        Helix Foundry's sample company: ontology, mappings, PostgreSQL dump
    insurance()   data.world's "Chat with your Data" benchmark: DDL, CSVs, OWL, R2RML, questions
"""

from __future__ import annotations

import io
import json
import logging
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)
RAW = Path(__file__).resolve().parents[2] / "data" / "01_raw"


def fetch(url: str, path: Path) -> Path:
    """Download `url` to `path` unless it is already there."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        log.info("Downloading %s", url)
        req = urllib.request.Request(url, headers={"User-Agent": "ontologies-learning-repo"})
        with urllib.request.urlopen(req, timeout=120) as r:  # noqa: S310 - fixed https URLs
            path.write_bytes(r.read())
    return path


def hub(repo: str, revision: str, filename: str) -> Path:
    """One file of a Hugging Face dataset repository at a pinned revision."""
    from huggingface_hub import hf_hub_download

    return Path(
        hf_hub_download(
            repo,
            filename,
            repo_type="dataset",
            revision=revision,
            local_dir=RAW / repo.split("/")[-1],
        )
    )


def arxiv(source: dict) -> dict:
    """ogbn-arxiv (Hu et al. 2020): 169,343 arXiv computer-science papers, 1,166,243
    citations, a 128-dimensional feature per paper (the mean word embedding of its title and
    abstract) and 40 subject areas. The split is by time: train on papers until 2017,
    validate on 2018, test on 2019 onwards. Read from the OGB release's CSV files."""
    f = lambda name, **kw: pd.read_csv(  # noqa: E731
        hub(source["repo"], source["revision"], f"raw_data/ogbn_arxiv/{name}.csv.gz"),
        header=None,
        **kw,
    )
    idx = {s: f(f"split/time/{s}")[0].to_numpy() for s in ("train", "valid", "test")}
    return {
        "X": f("raw/node-feat", dtype=np.float32).to_numpy(),
        "y": f("raw/node-label")[0].to_numpy(),
        "edges": f("raw/edge").to_numpy(),
        "year": f("raw/node_year")[0].to_numpy(),
        **idx,
    }


def bird(source: dict) -> dict:
    """BIRD mini-dev (Li et al. 2023; the 500-question release on the Hub): questions with
    evidence and gold SQL, the schema text the published baseline prompt uses, and the SQLite
    databases named in `source["databases"]` (real, dirty data: a Czech bank, a hospital's
    thrombosis records, Formula 1). Returns paths to the databases, not their rows."""
    q = pd.read_json(
        hub(source["repo"], source["revision"], "data/mini_dev_sqlite.jsonl"), lines=True
    )
    schemas = json.loads(
        hub(
            source["repo"], source["revision"], "baseline_inference/schemas/sqlite.json"
        ).read_text()
    )
    template = hub(
        source["repo"], source["revision"], "baseline_inference/prompt_template.txt"
    ).read_text()
    dbs = {
        d: str(hub(source["db_repo"], source["db_revision"], f"database/{d}/{d}_template.sqlite"))
        for d in source["databases"]
    }
    q = q[q.db_id.isin(dbs)].reset_index(drop=True)
    return {
        "questions": q,
        "schemas": {d: schemas[d] for d in dbs},
        "template": template,
        "databases": dbs,
    }


def sqlite_tables(path: str, tables: list[str]) -> dict[str, pd.DataFrame]:
    """Named tables of an SQLite file as data frames."""
    import sqlite3

    con = sqlite3.connect(path)
    return {t: pd.read_sql(f'select * from "{t}"', con) for t in tables}


def fb15k237(source: dict) -> dict:
    """FB15k-237 (Toutanova & Chen 2015) from the Hugging Face Hub at a pinned revision:
    tab-separated (head, relation, tail) triples in train / valid / test, as integer ids."""

    def read(split: str) -> pd.DataFrame:
        f = hub(source["repo"], source["revision"], f"data/{split}.txt")
        return pd.read_csv(f, sep="\t", names=["h", "r", "t"])

    splits = {s: read(s) for s in ("train", "valid", "test")}
    every = pd.concat(splits.values())
    entities = sorted(set(every.h) | set(every.t))
    relations = sorted(set(every.r))
    e, r = {x: i for i, x in enumerate(entities)}, {x: i for i, x in enumerate(relations)}
    out = {
        s: np.stack([d.h.map(e), d.r.map(r), d.t.map(e)], 1).astype(np.int64)
        for s, d in splits.items()
    }
    return {**out, "entities": entities, "relations": relations}


def acme(source: dict) -> dict:
    """Helix Foundry's sample company, Acme Corp (Apache 2.0), at a pinned commit: the agent
    bundle (`ontology_toml`, `mappings_toml`, competency questions) and the PostgreSQL dump
    its tables come from."""
    base = f"https://raw.githubusercontent.com/{source['repo']}/{source['commit']}"
    bundle = json.loads(
        fetch(f"{base}/backend/sample/acme.json", RAW / "acme" / "acme.json").read_text()
    )
    sql = fetch(f"{base}/local/acme/acme.sql", RAW / "acme" / "acme.sql").read_text()
    return {
        "ontology_toml": bundle["ontology_toml"],
        "mappings_toml": bundle["mappings_toml"],
        "items": bundle["draft"]["draft"]["items"],
        "sql": sql,
    }


def insurance(source: dict) -> dict:
    """data.world's "Chat with your Data" benchmark (Sequeda, Allemang & Jacob 2023; Apache
    2.0) at a pinned commit: the OMG Property & Casualty DDL, its CSV tables, the OWL
    ontology, the R2RML mapping and the questions with their reference SQL and SPARQL."""
    base = f"https://raw.githubusercontent.com/{source['repo']}/{source['commit']}/ACME_Insurance"
    root = RAW / "insurance"
    text = {
        "ddl": fetch(f"{base}/DDL/ACME_small.ddl", root / "ACME_small.ddl").read_text(),
        "ontology": fetch(f"{base}/ontology/insurance.ttl", root / "insurance.ttl").read_text(),
        "questions": fetch(
            f"{base}/investigation/acme-benchmark.ttl", root / "acme-benchmark.ttl"
        ).read_text(),
        "r2rml": fetch(
            f"{base}/data/data.world_P%26C_Insurance_Ontology_V1.r2rml", root / "mapping.r2rml"
        ).read_text(),
    }
    tables = {
        t: pd.read_csv(io.StringIO(fetch(f"{base}/data/{t}.csv", root / f"{t}.csv").read_text()))
        for t in source["tables"]
    }
    return {**text, "tables": tables}
