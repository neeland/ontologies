"""Pipelines: `graph`, `kg`, `foundry`, `llm`.

Each model is a namespace inside its pipeline, so you can run one model:

    kedro run --pipeline llm --namespaces sql,kg

`offline` is every pipeline that needs no language model (what CI runs).
"""

from kedro.pipeline import Pipeline

from ontologies.pipelines import foundry, graph, kg, llm


def register_pipelines() -> dict[str, Pipeline]:
    pipes = {
        "graph": graph.create_pipeline(),
        "kg": kg.create_pipeline(),
        "foundry": foundry.create_pipeline(),
        "llm": llm.create_pipeline(),
    }
    pipes["offline"] = pipes["graph"] + pipes["kg"] + pipes["foundry"]
    pipes["__default__"] = sum(pipes.values(), Pipeline([]))
    return pipes
