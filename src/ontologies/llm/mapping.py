"""Drafting a migration mapping: which ontology property does each source column feed?

    map_names   no language model: the property whose name is most like the column's
    map_llm     the model reads the ontology, the table's columns and three sample rows

Scored column by column against the mapping Helix Foundry ships for its sample company
(`mappings.toml`, written with its agent and reviewed by its authors): a column is right when
the set of properties drafted for it equals the set the reference binds it to, and a column
the reference leaves out is right only if the draft leaves it out too.

The ontology then acts as the validator: a drafted target that is not `Type.property` of a
defined type is reported and dropped before scoring. Nothing here executes a migration; the
load and its audit are `ontology/graph.py`.

Limits: one small, clean, well-named schema (6 tables); the reference is one reasonable
mapping, not the only one.
"""

from __future__ import annotations

import json
import re
from difflib import SequenceMatcher

import pandas as pd
import tomllib

from ontologies.llm.client import ask
from ontologies.ontology.schema import Ontology

PROMPT = (
    "You are mapping a source table into an ontology for a data migration.\n\nOntology:\n"
    "{ontology}\n\nSource table `{table}` (three sample rows):\n{sample}\n\nFor every column of "
    "the table, list the ontology properties it feeds, each written Type.property. A foreign-key "
    "column feeds the key property of the type it refers to. A column can feed more than one "
    "property, or none (an empty list) if the ontology has no place for it.\nAnswer with one JSON "
    'object and nothing else: {{"column": ["Type.property", ...], ...}}'
)


def gold(mappings_toml: str, ontology: Ontology) -> dict[tuple[str, str], set[str]]:
    """(table, column) -> the properties the reference mapping binds it to. A keyless type's
    identity is its `name`."""
    out: dict[tuple[str, str], set[str]] = {}
    for m in tomllib.loads(mappings_toml)["mappings"].values():
        table = re.fullmatch(r"\{\{table:([\w ]+)\}\}", m["source"]).group(1)
        for b in m["bind"].values():
            specs = {**b.get("key", {}), **b.get("props", {})}
            if "name" in b:
                specs["name"] = b["name"]
            for prop, spec in specs.items():
                column = spec if isinstance(spec, str) else spec["field"]
                out.setdefault((table, column), set()).add(f"{b['type']}.{prop}")
    return out


def by_name(column: str, ontology: Ontology, threshold: float) -> list[str]:
    """The baseline: the one property whose name is most similar to the column's, if any is
    similar enough."""
    best, target = 0.0, None
    for t in ontology.types.values():
        for prop in t.props:
            score = SequenceMatcher(None, column.lower(), prop.lower()).ratio()
            if score > best:
                best, target = score, f"{t.name}.{prop}"
    return [target] if target and best >= threshold else []


def valid(targets: list, ontology: Ontology) -> tuple[list[str], list[str]]:
    """Split drafted targets into those the ontology defines and the reasons for the rest."""
    keep, errors = [], []
    for target in targets:
        type_name, _, prop = str(target).partition(".")
        t = ontology.types.get(type_name)
        if t is None:
            errors.append(f"{target}: {type_name} is not a defined type")
        elif prop not in t.props and not (prop == "name" and not t.key):
            errors.append(f"{target}: {type_name} has no property {prop}")
        else:
            keep.append(str(target))
    return keep, errors


def draft(arm: dict, ctx: dict) -> list[dict]:
    """One row per source column: the drafted targets, what the validator dropped, and
    whether the result equals the reference."""
    onto, rows = ctx["ontology"], []
    for table, frame in ctx["tables"].items():
        if arm.get("model"):
            prompt = PROMPT.format(ontology=onto.describe(), table=table,
                                   sample=frame.head(3).to_csv(index=False))  # fmt: skip
            answer = ask(prompt, arm["model"], system=None)
            found = json.loads(re.search(r"\{.*\}", answer, re.S).group(0))
        else:
            found = {c: by_name(c, onto, arm["threshold"]) for c in frame.columns}
        for column in frame.columns:
            keep, errors = valid(found.get(column) or [], onto)
            want = ctx["gold"].get((table, column), set())
            rows.append({
                "question": f"{table}.{column}", "quadrant": table,
                "query": ", ".join(sorted(keep)),
                "repairs": 0, "unknown": False, "flagged": bool(errors),
                "first_errors": " | ".join(errors), "gold_flagged": False,
                "first_correct": set(keep) == want, "correct": set(keep) == want,
                "reference": ", ".join(sorted(want)),
            })  # fmt: skip
    return rows


def context(source: dict) -> dict:
    """Helix Foundry's sample: its ontology, its tables and its reference mapping."""
    from ontologies import data
    from ontologies.ontology.graph import source_tables

    src = data.acme(source)
    onto = Ontology.parse(src["ontology_toml"], src["items"])
    tables = source_tables(src["sql"])
    return {"ontology": onto, "tables": tables, "gold": gold(src["mappings_toml"], onto),
            "questions": pd.DataFrame(), "left_out": 0}  # fmt: skip
