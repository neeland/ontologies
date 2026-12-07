"""Ontologies for language-model applications: question answering over enterprise data.

    sql, kg, kg_check        the insurance benchmark of Sequeda et al. (2023) and the
                             ontology-based query check of Allemang & Sequeda (2024)
    bird_base, bird_check    BIRD mini-dev on real, dirty databases from the Hub, without
                             and with a check against an ontology profiled from the data
    map_names, map_llm       drafting a migration mapping for Helix Foundry's sample, scored
                             column by column against the mapping it ships

kedro run --pipeline llm                  # calls the model (answers are cached on disk)
kedro run --pipeline llm --namespaces sql,kg
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import numpy as np
import pandas as pd
from kedro.pipeline import Pipeline, node, pipeline

from ontologies import data, plots
from ontologies.findings import gaps
from ontologies.llm import bird, kgqa, mapping
from ontologies.pipelines.common import model_pipeline

MODELS = ["sql", "kg", "kg_check", "bird_base", "bird_check", "map_names", "map_llm"]
GROUPS = {
    "insurance": ["sql", "kg", "kg_check"],
    "bird": ["bird_base", "bird_check"],
    "mapping": ["map_names", "map_llm"],
}


@lru_cache(maxsize=4)
def context(benchmark: str, source_json: str, max_values: int) -> dict:
    """Everything an arm needs, built once per run: the data in both forms, the reference
    answers, and the ontology (parsed OWL, or profiled from the database)."""
    source = json.loads(source_json)
    if benchmark == "mapping":
        return mapping.context(source)
    if benchmark == "bird":
        d = data.bird(source)
        gold = {
            q.question_id: bird.execute(d["databases"][q.db_id], q.SQL)[0]
            for q in d["questions"].itertuples()
        }
        ontos = {k: bird.profile(v, max_values) for k, v in d["databases"].items()}
        q = d["questions"][[bool(gold[i]) for i in d["questions"].question_id]].reset_index(
            drop=True
        )
        return {
            **d,
            "questions": q,
            "gold": gold,
            "ontologies": ontos,
            "left_out": len(d["questions"]) - len(q),
        }
    d = data.insurance(source)
    con = kgqa.database(d["tables"])
    kg = kgqa.knowledge_graph(d["r2rml"], con)
    q = kgqa.questions(d["questions"])
    for lang in ("sql", "sparql"):
        q[f"{lang}_rows"] = [kgqa.run(text, lang, con, kg) for text in q[lang]]
    # Scored: questions whose two reference queries both run here and return rows.
    usable = q.sql_rows.map(bool) & q.sparql_rows.map(bool)
    return {
        "ddl": d["ddl"],
        "ontology": d["ontology"],
        "schema": kgqa.schema(d["ontology"]),
        "con": con,
        "kg": kg,
        "questions": q[usable].reset_index(drop=True),
        "left_out": int((~usable).sum()),
        "triples": len(kg),
    }


def run_arm(model: dict, sources: dict, run: dict) -> tuple[pd.DataFrame, dict]:
    """Answer every question of the arm's benchmark. Threads only overlap the model calls;
    SQLite and rdflib work happens one question at a time inside each call."""
    ctx = context(
        model["benchmark"],
        json.dumps(sources[model["benchmark"]], sort_keys=True),
        run["max_values"],
    )
    if model["benchmark"] == "mapping":  # one row per source column, not per question
        rows = mapping.draft(model, ctx)
    else:
        q = ctx["questions"].head(run.get("max_questions") or len(ctx["questions"]))
        one = bird.answer if model["benchmark"] == "bird" else kgqa.answer
        if model["benchmark"] != "bird":  # sqlite3 connections belong to one thread
            rows = [one(r, model, ctx) for _, r in q.iterrows()]
        else:
            with ThreadPoolExecutor(run["workers"]) as pool:
                rows = list(pool.map(lambda r: one(r, model, ctx), [r for _, r in q.iterrows()]))
    rows = pd.DataFrame(rows)
    rows["left_out"] = ctx["left_out"]
    return rows, {
        "runs": [[{"epoch": 0, "questions": len(rows), "repairs": int(rows.repairs.sum())}]]
    }


def evaluate(rows: pd.DataFrame) -> dict:
    """Execution accuracy over the scored questions; `unknown_share`: the system abstained;
    `error_share`: it answered and was wrong. `repaired_share`: questions sent back at least
    once. `rescued` / `broken`: questions a repair turned from wrong to right / right to
    wrong. `false_alarm_share`: gold queries the check flags (check arms only). `left_out`:
    benchmark questions not scored (reference query empty or not runnable)."""
    acc = float(rows.correct.mean())
    unknown = float(rows.unknown.mean())
    se = float(np.sqrt(acc * (1 - acc) / len(rows)))
    return {
        "accuracy": acc,
        "accuracy_se": se,
        "unknown_share": unknown,
        "error_share": 1 - acc - unknown,
        "repaired_share": float((rows.repairs > 0).mean()),
        "false_alarm_share": float(rows.gold_flagged.mean()),
        "repaired": int((rows.repairs > 0).sum()),
        "rescued": int((~rows.first_correct & rows.correct).sum()),
        "broken": int((rows.first_correct & ~rows.correct).sum()),
        "still_flagged": int(rows.flagged.sum()),
        "n_questions": len(rows),
        "left_out": int(rows.left_out.iloc[0]),
        "n_runs": 1,
    }


def figures(rows: pd.DataFrame) -> dict:
    by = rows.groupby("quadrant").correct.mean()
    return plots.named(
        {"by_group": plots.bars(by.to_dict(), "execution accuracy", "Accuracy by question group")}
    )


def compare(*inputs):
    """Leaderboard and the findings: within each benchmark, which arm's gain is real?
    Paired over questions; a question's loss is 0 if answered correctly, else 1."""
    metrics, rows = inputs[: len(MODELS)], dict(zip(MODELS, inputs[len(MODELS) :]))
    table = pd.DataFrame([{"model": n, **m} for n, m in zip(MODELS, metrics)])
    found = pd.concat(
        [
            gaps({a: 1.0 - rows[a].correct.to_numpy(float) for a in arms})
            for arms in GROUPS.values()
        ],
        ignore_index=True,
    )
    fig = plots.bars(
        dict(zip(table.model, table.accuracy)),
        "execution accuracy",
        "Question answering with and without an ontology",
        errors=dict(zip(table.model, 1.96 * table.accuracy_se)),
    )
    return (
        table,
        found,
        plots.named({"accuracy": fig, "gaps": plots.gaps(found, "Which gains are real?")}),
    )


def create_pipeline(**kwargs) -> Pipeline:
    shared = {"params:llm.sources", "params:llm.run"}
    models = sum(
        (
            model_pipeline(
                "llm",
                "llm",
                m,
                fit=(
                    run_arm,
                    ["params:model", "params:llm.sources", "params:llm.run"],
                    ["llm_rows", "llm_history"],
                ),
                evaluate=(evaluate, ["llm_rows"]),
                figures=(figures, ["llm_rows"]),
                shared=shared,
            )
            for m in MODELS
        ),
        Pipeline([]),
    )
    comp = node(
        compare,
        [f"{m}.llm_metrics" for m in MODELS] + [f"{m}.llm_rows" for m in MODELS],
        ["llm_leaderboard", "llm_findings", "llm_comparison_figures"],
        name="compare_llm_arms",
    )
    return pipeline(models + pipeline([comp]), tags="llm")
