#!/usr/bin/env python3
"""Fill every number in the lessons and the README from the frozen reference run in
reference/ (never type numbers by hand). `--check` changes nothing and fails if a file is
out of date or a key is unknown (CI).

In a lesson, write a placeholder ⟪model.metric⟫. This script replaces it with the value
wrapped in invisible markers, <!--r:model.metric-->47.179<!--/r-->, so a new reference run
(`scripts/freeze_reference.py`) refreshes every number in place. Keys:

  <model>.<metric>          reference/metrics.csv
  <model>.status            PASS / FAIL from reconciliation.csv ("not reconciled" if no benchmark)
  gap.<worse>.<better>      a gap between two models with its 95% interval (findings.gaps)
  verdict.<worse>.<better>  "real" or "not distinguishable"
  finding.<model>.<column>  a column of a findings table that has one row per model
  audit.<mapping>.<column>  a count of reference/foundry_audit.csv (rows_in, orphans, ...)
  count.PASS, count.FAIL    benchmarked metrics over all models
  env.<key>                 reference/environment.json (frozen, commit, device, version)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "reference"
PLACEHOLDER = re.compile(r"⟪([\w.]+)⟫|<!--r:([\w.]+)-->.*?<!--/r-->")


def collect() -> dict[str, str]:
    values: dict[str, str] = {}
    metrics = pd.read_csv(REF / "metrics.csv")
    for r in metrics.itertuples():
        values[f"{r.model}.{r.metric}"] = fmt(r.metric, r.value)
    rec = pd.read_csv(REF / "reconciliation.csv")
    for model in metrics.model.unique():
        status = set(rec[rec.model == model].status)
        values[f"{model}.status"] = (
            "**FAIL**" if "FAIL" in status else "PASS" if status else "not reconciled"
        )
    for status in ("PASS", "FAIL"):
        values[f"count.{status}"] = str(int((rec.status == status).sum()))
    for path in sorted(REF.glob("*_findings.csv")):
        table = pd.read_csv(path)
        if "worse" in table:  # findings.gaps: one row per pair of models
            for r in table.itertuples():
                pair = f"{r.worse}.{r.better}"
                values[f"gap.{pair}"] = f"{r.gap:.3f} ({r.ci_low:.3f} to {r.ci_high:.3f})"
                values[f"verdict.{pair}"] = r.verdict
        else:  # one row per model
            for row in table.to_dict("records"):
                for k, v in row.items():
                    if k != "model" and pd.notna(v):
                        values[f"finding.{row['model']}.{k}"] = (
                            v if isinstance(v, str) else fmt(k, v)
                        )
    if (REF / "foundry_audit.csv").exists():  # the migration audit: one row per table mapping
        for row in pd.read_csv(REF / "foundry_audit.csv").to_dict("records"):
            for k in (
                "rows_in",
                "objects_out",
                "duplicates",
                "rejected",
                "orphans",
                "columns",
                "columns_mapped",
            ):
                values[f"audit.{row['mapping']}.{k}"] = f"{int(row[k]):,}"
    env = json.loads((REF / "environment.json").read_text())
    values.update({f"env.{k}": str(v) for k, v in env.items() if not isinstance(v, dict)})
    return values


def fmt(key: str, v) -> str:
    if pd.isna(v):
        return "n/a"
    if key.endswith(("_share", "accuracy")) or key.startswith(
        ("accuracy", "test_accuracy", "val_accuracy")
    ):
        return f"{100 * v:.1f}%"
    if key.startswith(("mrr", "hits")):
        return f"{v:.3f}"
    if float(v) == int(v):  # counts
        return f"{int(v):,}"
    return f"{v:.3f}"


def main(check: bool = False) -> int:
    values = collect()
    missing, stale = set(), []
    for doc in [ROOT / "README.md", *sorted((ROOT / "lessons").glob("[0-9][0-9] *.md"))]:
        text = doc.read_text(encoding="utf-8")

        def repl(m: re.Match) -> str:
            key = m.group(1) or m.group(2)
            if key not in values:
                missing.add(key)
                return m.group(0)
            return f"<!--r:{key}-->{values[key]}<!--/r-->"

        new = PLACEHOLDER.sub(repl, text)
        if new != text:
            stale.append(doc.relative_to(ROOT))
            if not check:
                doc.write_text(new, encoding="utf-8")
                print("updated", doc.relative_to(ROOT))
    # A key of a model whose pipeline is not frozen yet stays a placeholder: pending, not wrong.
    models = {k.split(".")[0] for k in values}
    pending = {k for k in missing if not set(k.split(".")) & models}
    missing -= pending
    if pending:
        print(f"pending ({len(pending)} keys of pipelines not frozen yet):", *sorted(pending)[:6])
    for k in sorted(missing):
        print("no value for", k, "(not in reference/)")
    if check and stale:
        print("out of date (run scripts/fill_results.py):", *stale)
    return int(bool(missing) or (check and bool(stale)))


if __name__ == "__main__":
    sys.exit(main(check="--check" in sys.argv))
