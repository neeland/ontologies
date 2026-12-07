"""The ontology type system (Palantir's object, link and action types, in Helix Foundry's
open format) loaded with real tables: what type-checks, what the data breaks, and what a
migration through the ontology keeps, drops and cannot place.

    acme         Helix Foundry's sample company: its own ontology, mappings and tables (clean)
    thrombosis   BIRD's hospital database from the Hub with our ontology and mappings (dirty)

kedro run --pipeline foundry
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
from kedro.pipeline import Pipeline, node, pipeline

from ontologies import data, plots
from ontologies.ontology import graph, logic
from ontologies.ontology.schema import Ontology
from ontologies.pipelines.common import model_pipeline

MODELS = ["acme", "thrombosis"]
ROOT = Path(__file__).resolve().parents[4]


def build(model: dict) -> tuple[dict, dict]:
    """Fetch the source, parse and type-check the ontology, load the tables through the
    mappings. Returns the bundle the other nodes read, and the load's step counts."""
    if model["kind"] == "helix_bundle":
        src = data.acme(model["source"])
        onto = Ontology.parse(src["ontology_toml"], src["items"])
        mappings, tables = src["mappings_toml"], graph.source_tables(src["sql"])
    else:  # ontology and mappings from this repo, tables from a Hub SQLite database
        onto = Ontology.parse((ROOT / model["ontology"]).read_text())
        mappings = (ROOT / model["mappings"]).read_text()
        db = data.bird(model["source"])["databases"][model["source"]["databases"][0]]
        tables = data.sqlite_tables(db, model["tables"])
    g = graph.load(mappings, tables, onto)
    bundle = {"ontology": onto, "graph": g, "mappings": mappings, "tables": tables, "config": model}
    steps = {
        "runs": [
            [
                {
                    "epoch": 0,
                    "rows": sum(len(t) for t in tables.values()),
                    "objects": len(g.objects),
                    "links": len(g.links),
                }
            ]
        ]
    }
    return bundle, steps


def evaluate(bundle: dict, analysis: dict) -> dict:
    """The ontology as a type system (definition problems, questions that type-check and that
    the tables can answer), the load as a migration (rows traced, rejected, duplicated,
    orphaned, columns kept) and the logic (rules derived, constraints broken, edits blocked)."""
    onto, g, today = bundle["ontology"], bundle["graph"], date.fromisoformat(analysis["today"])
    audit = graph.reconcile(g, bundle["mappings"], bundle["tables"], onto)
    answered = [bool(g.walk(q.path, onto)) for q in onto.questions.values()]
    edits = [
        logic.apply_action(g, onto, (e["type"], tuple(e["key"])), e["set"], today)
        for e in bundle["config"].get("edits", [])
    ]
    return {
        "n_types": len(onto.types),
        "n_link_types": len(onto.links),
        "n_rules": len(onto.rules),
        "n_constraints": len(onto.constraints),
        "definition_problems": len(onto.validate()),
        "n_questions": len(answered),
        "questions_answered": sum(answered),
        "rows_in": int(audit.rows_in.sum()),
        "objects": len(g.objects),
        "links": len(g.links),
        "rows_traced_share": float(audit.objects_out.sum() / audit.rows_in.sum()),
        "rejected": int(audit.rejected.sum()),
        "duplicates": int(audit.duplicates.sum()),
        "orphans": len(g.orphans),
        "required_link_breaks": len(graph.cardinality_breaks(g, onto)),
        "columns_mapped_share": float(audit.columns_mapped.sum() / audit["columns"].sum()),
        "derived_facts": sum(len(logic.evaluate(r, g, today)) for r in onto.rules.values()),
        "violations": sum(len(logic.evaluate(c, g, today)) for c in onto.constraints.values()),
        "edits_proposed": len(edits),
        "edits_blocked": sum(not e["applied"] for e in edits),
        "n_tools": len(logic.tools(onto)),
        "n_runs": 1,
    }


def figures(bundle: dict) -> dict:
    audit = graph.reconcile(
        bundle["graph"], bundle["mappings"], bundle["tables"], bundle["ontology"]
    )
    audit = audit.rename(columns={"objects_out": "objects made"})
    fig = plots.stacked(
        audit,
        "table",
        ["objects made", "duplicates", "rejected"],
        "Where every source row went",
        "rows",
    )
    return plots.named({"audit": fig})


def compare(*inputs):
    """Leaderboard (one row per ontology), the per-table migration audit of both, and the
    finding: is the load complete, and if not, why."""
    metrics, bundles = inputs[: len(MODELS)], inputs[len(MODELS) :]
    table = pd.DataFrame([{"model": n, **m} for n, m in zip(MODELS, metrics)])
    found = table[
        [
            "model",
            "rows_in",
            "objects",
            "rejected",
            "duplicates",
            "orphans",
            "violations",
            "required_link_breaks",
            "questions_answered",
            "n_questions",
        ]
    ].copy()
    clean = (found.rejected + found.duplicates + found.orphans + found.violations) == 0
    found["verdict"] = clean.map(
        {True: "complete and clean", False: "loaded with reported defects"}
    )
    audits = pd.concat(
        [
            graph.reconcile(b["graph"], b["mappings"], b["tables"], b["ontology"]).assign(model=n)
            for n, b in zip(MODELS, bundles)
        ],
        ignore_index=True,
    )
    fig = plots.stacked(
        table,
        "model",
        ["rejected", "duplicates", "orphans", "violations"],
        "Defects the ontology reports, by source",
        "count",
    )
    return table, found, audits, plots.named({"defects": fig})


def create_pipeline(**kwargs) -> Pipeline:
    shared = {"params:foundry.analysis"}
    models = sum(
        (
            model_pipeline(
                "foundry",
                "foundry",
                m,
                fit=(build, ["params:model"], ["foundry_model", "foundry_history"]),
                evaluate=(evaluate, ["foundry_model", "params:foundry.analysis"]),
                figures=(figures, ["foundry_model"]),
                shared=shared,
            )
            for m in MODELS
        ),
        Pipeline([]),
    )
    comp = node(
        compare,
        [f"{m}.foundry_metrics" for m in MODELS] + [f"{m}.foundry_model" for m in MODELS],
        ["foundry_leaderboard", "foundry_findings", "foundry_audit", "foundry_comparison_figures"],
        name="compare_ontologies",
    )
    return pipeline(models + pipeline([comp]), tags="foundry")
