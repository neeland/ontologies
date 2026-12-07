#!/usr/bin/env python3
"""Every paper, dataset and model the repo rests on, as the Hugging Face Hub sees it today.

One table for a reviewer (AGENTS.md §9: the ground truth must be easy to see):

- **Pinned datasets** (each `repo` + `revision` in `conf/base/parameters_*.yml`): the pinned
  revision still resolves, whether it is the Hub's current one, and the row count the
  Dataset Viewer reports (for the current revision: say so if it differs from the pin).
- **Papers** (each `arXiv:` id in `Papers and Data.md`): its hf.co/papers page and the Hub
  datasets, models and Spaces that cite it, so a reader can find code and data for it.
- **Hub links** (each huggingface.co dataset, model or collection linked in
  `Papers and Data.md`, candidates included): it still exists.

Public endpoints only; `HF_TOKEN`, if set, raises rate limits. Nothing is downloaded.

    python3 scripts/hf_sources.py            # print the table (markdown)
    python3 scripts/hf_sources.py --check    # exit 1 if a pin, a linked paper page or a
                                             # linked Hub repo is gone (link-check workflow)
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "Papers and Data.md"
HUB = "https://huggingface.co"
VIEWER = "https://datasets-server.huggingface.co"
ARXIV = re.compile(r"arXiv:(\d{4}\.\d{4,5})")
HUB_LINK = re.compile(
    r"huggingface\.co/(datasets/|spaces/|collections/|papers/)?(?!docs/|settings/)"
    r"([\w.-]+/[\w.-]+|\d{4}\.\d{4,5})"
)


def get(url: str) -> dict | list | None:
    """JSON at `url`, or None on 404 (anything else raises: a check must not pass silently)."""
    headers = {"User-Agent": "ontologies-learning-repo"}
    if os.environ.get("HF_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['HF_TOKEN']}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:  # noqa: S310
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code in (401, 404):  # the Hub answers 401 for a repo that does not exist
            return None
        raise


def pins() -> dict[tuple[str, str], list[str]]:
    """(Hub dataset, revision) -> the parameter files pinning it. GitHub sources use `commit`."""
    out: dict[tuple[str, str], list[str]] = {}

    def walk(node, where):
        if isinstance(node, dict):
            for repo, rev in (("repo", "revision"), ("db_repo", "db_revision")):
                if repo in node and rev in node:
                    out.setdefault((node[repo], str(node[rev])), []).append(where)
            for v in node.values():
                walk(v, where)
        elif isinstance(node, list):
            for v in node:
                walk(v, where)

    for f in sorted((ROOT / "conf/base").glob("parameters_*.yml")):
        walk(yaml.safe_load(f.read_text()), f.name)
    return out


def datasets_table() -> tuple[list[str], list[str]]:
    rows, bad = [], []
    for (repo, rev), where in pins().items():
        pinned = get(f"{HUB}/api/datasets/{repo}/revision/{rev}")
        info = get(f"{HUB}/api/datasets/{repo}")
        size = get(f"{VIEWER}/size?dataset={repo}") or {}
        n = (size.get("size") or {}).get("dataset", {}).get("num_rows")
        current = info and info.get("sha", "").startswith(rev[:8])
        if not pinned:
            bad.append(f"dataset {repo}@{rev[:8]}: pinned revision not found")
        rows.append(
            f"| [`{repo}`]({HUB}/datasets/{repo}) | `{rev[:8]}` "
            f"| {'yes' if pinned else '**MISSING**'} "
            f"| {'yes' if current else 'no (Hub has moved on)'} "
            f"| {f'{n:,}' if n else 'no viewer'} | {', '.join(sorted(set(where)))} |"
        )
    head = [
        "| Dataset | Pin | Pin resolves | Pin is current | Rows (viewer, current) | Pinned in |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    return head + rows, bad


def papers_table(text: str) -> tuple[list[str], list[str]]:
    rows, bad = [], []
    claimed = {m.group(2) for m in HUB_LINK.finditer(text) if m.group(1) == "papers/"}
    for pid in dict.fromkeys(ARXIV.findall(text)):
        page = get(f"{HUB}/api/papers/{pid}")
        if pid in claimed and not page:
            bad.append(f"paper {pid}: linked hf.co/papers page is gone")
        linked = {
            k: [
                x["id"]
                for x in get(f"{HUB}/api/{k}?filter=arxiv:{pid}&limit=5&sort=downloads") or []
            ]
            for k in ("datasets", "models", "spaces")
        }
        cell = lambda ids: ", ".join(f"`{i}`" for i in ids) or "none"  # noqa: E731
        title = " ".join((page or {}).get("title", "").split())
        rows.append(
            f"| [{pid}]({HUB}/papers/{pid}) {title} | {'yes' if page else 'not indexed'} "
            f"| {cell(linked['datasets'])} | {cell(linked['models'])} | {cell(linked['spaces'])} |"
        )
    head = [
        "| Paper | Hub page | Datasets citing it | Models citing it | Spaces citing it |",
        "| --- | --- | --- | --- | --- |",
    ]
    return head + rows, bad


def links_table(text: str) -> tuple[list[str], list[str]]:
    rows, bad = [], []
    kinds = {
        "datasets/": "datasets",
        "spaces/": "spaces",
        "collections/": "collections",
        None: "models",
    }
    for kind, rid in dict.fromkeys((m.group(1), m.group(2)) for m in HUB_LINK.finditer(text)):
        if kind == "papers/" or "/" not in rid:
            continue
        found = get(f"{HUB}/api/{kinds[kind]}/{rid}") is not None
        if not found:
            bad.append(f"{kinds[kind]} {rid}: not found on the Hub")
        rows.append(
            f"| {kinds[kind]} | [`{rid}`]({HUB}/{kind or ''}{rid}) | {'yes' if found else '**GONE**'} |"
        )
    return ["| Kind | Hub repo | Exists |", "| --- | --- | --- |"] + rows, bad


def main(argv: list[str]) -> int:
    text = DOC.read_text(encoding="utf-8")
    bad = []
    for title, (table, problems) in (
        ("Pinned datasets", datasets_table()),
        ("Papers", papers_table(text)),
        ("Hub links in Papers and Data.md", links_table(text)),
    ):
        print(f"\n## {title}\n")
        print("\n".join(table))
        bad += problems
    if bad:
        print("\nProblems:\n" + "\n".join(f"- {b}" for b in bad))
    return 1 if bad and "--check" in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
