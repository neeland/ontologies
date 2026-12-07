---
name: build-lesson
description: Take a graph, knowledge-graph, ontology or language-model technique from a paper to a lesson in this ontologies repo. Finds the paper and its published result with Exa, implements it as a namespace of a Kedro pipeline, reconciles it (PASS/FAIL or a stated COMPARABLE verdict), exports figures and writes the Marp slide deck. Use when asked to add, reproduce or benchmark a model, technique or paper, or to add a lesson.
argument-hint: <model, technique or paper> [pipeline: graph|kg|foundry|llm]
---

# Build a lesson

Goal: new theory → workable, reconciled analysis, fast. Read `AGENTS.md` first.

## 1. Scope (no tools)

- Domain pipeline (`graph`, `kg`, `foundry`, `llm`, or a new one), the baseline
  it must beat, and 3 objectives the learner can *do*.
- If the model is a variant of an existing one, add it as a new namespace, not a new
  pipeline.

## 2. Research: paper, equations and a benchmark

```bash
curl -sS -X POST "https://api.exa.ai/search" \
  -H "Content-Type: application/json" -H "x-api-key: $EXA_API_KEY" \
  -d '{"query": "<model or technique> paper with results table", "type": "auto", "numResults": 8,
       "includeDomains": ["arxiv.org", "openreview.net", "dl.acm.org", "huggingface.co", "palantir.com", "github.com"]}' \
  | jq -r '.results[] | "\(.publishedDate[:10])  \(.title)  \(.url)"'
curl -s "https://api.crossref.org/works/<DOI>" | jq '.message | {author: [.author[].family], year: .issued["date-parts"][0][0], title: .title[0], journal: ."container-title"[0], volume, issue, page}'
```

- Use `exa-contents` with a `summary` query to read abstracts before you describe a paper.
- Find a **reference result** on a public dataset (paper table or figure, or the authors'
  released code and notebooks). Record it with its source in
  `conf/base/parameters_benchmarks.yml`. No like-for-like result: say so, and back-test.

## 3. Implement and run

1. Model class in `src/ontologies/<models|ontology|llm>/`; register it.
2. Parameters under `<domain>.models.<name>`; add the namespace to the pipeline's `MODELS`.
3. `kedro run --env smoke --pipeline <domain> --namespaces <name>` until clean.
4. Reference run: `kedro run --pipeline <domain> --namespaces <baseline>,<name>`.
   Check `data/08_reporting/<domain>/<name>/reconciliation.csv`. Investigate any FAIL
   before writing the lesson; never loosen a tolerance to make it pass.
5. Add a test in `tests/` for the model's defining property (e.g. initialisation).

## 4. Write the lesson

- Copy `.claude/skills/build-lesson/template.md` to `lessons/NN Title.md`. Theory: one or
  two equations. Then a `## Core ideas` slide of 5 to 7 click-through `<details>` panels
  that explain each idea in depth with its equation and the settings the code uses (rules
  in `AGENTS.md`; run `python3 scripts/fix_math.py`). Label every equation with the model's name and its citation, define every symbol in a `where …` line, and run `python3 scripts/link_citations.py` so citations click through to the papers. Results: real numbers from the run and figures exported with
  `python3 scripts/export_figures.py`.
- Prefer a dataset on the Hugging Face Hub that is real and dirty enough to break a naive
  method; pin its revision in the parameters and record it in `Papers and Data.md`.
- Add the lesson to the README table.

## 5. Verify, then report

```bash
pytest -q && kedro run --env smoke --pipeline offline && python3 scripts/check_links.py
```

Report: the model, the benchmark and whether it reconciled, the figures, the papers
cited, and anything you could not reproduce. Do not commit unless asked.
