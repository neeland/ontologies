# Maintenance

How this repo stays correct. Agent rules: [AGENTS.md](./AGENTS.md). History: [CHANGELOG.md](./CHANGELOG.md).

## On every commit

1. **Changelog:** add a line under `Unreleased` in [CHANGELOG.md](./CHANGELOG.md). CI fails a pull request that does not touch it.
2. **This file:** update it in the same commit when a workflow, script, check or known issue below changes.
3. **Documentation travels with the code:** a change to a model, check, metric or setting updates its docstring, its `conf/base/parameters_*.yml` comment and its lesson in the same commit. Deviations from the benchmark paper are stated with their reason.
4. **No hand-typed results:** numbers in lessons and the README are `<!--r:key-->` markers filled from `reference/` by `scripts/fill_results.py`.
5. **Checks pass:**

```bash
ruff check . && ruff format --check src tests
pytest -q                                   # includes: lessons and README agree with reference/
kedro run --env smoke --pipeline offline    # graph, kg, foundry
python3 scripts/check_readmes.py            # folder READMEs match the code (also the pre-push hook)
python3 scripts/check_links.py              # 0 broken
python3 scripts/link_citations.py --check   # citations click through
```

## When results change

```bash
scripts/full_run.sh                         # kedro run at the reference setup, then freeze
python3 scripts/freeze_reference.py llm     # or: freeze only the pipelines that were re-run
git diff reference/ lessons/ README.md      # review every number that moved
```

`scripts/freeze_reference.py` refuses a run that is not the reference setup. Say in the changelog which numbers moved and why. A PASS that turns into a FAIL is reported, never tuned away.

**Language-model numbers move between runs.** Answers are cached in `data/02_intermediate/llm_cache/` (not committed), so a re-run on the same machine repeats them; delete the cache to ask again. `reference/llm_answers.csv` keeps every query of the frozen run.

| File in `reference/` | Holds |
| --- | --- |
| `metrics.csv` | every metric of every model |
| `reconciliation.csv` | paper value, this repo's value, tolerance, PASS/FAIL, source |
| `<pipeline>_findings.csv` | which gaps between methods are real; per-ontology findings |
| `foundry_audit.csv` | the migration audit, one row per table mapping |
| `llm_answers.csv` | every question with the generated query, repairs and score |
| `environment.json` | date, commit, device, language model and package versions |

## Routine upkeep

| Task | How |
| --- | --- |
| Add a model, technique or paper | `/build-lesson`; steps in [AGENTS.md](./AGENTS.md) §5 |
| Refactor check (after extending code) | `/refactor-check` |
| Update vendored agent skills | `scripts/update_*_skills.sh` (each with a `.ps1` twin); review the diff: skills are instructions agents follow |
| Move a dataset pin | change the revision in `conf/base/parameters_*.yml`, re-run, freeze, update `Papers and Data.md` |
| Check the Hub sources | `python3 scripts/hf_sources.py`: pins still resolve, whether the Hub has moved on, row counts, what cites each paper (weekly in the link-check workflow, `--check`) |
| Publish a frozen run | `python3 scripts/publish_reference.py`, read `data/hub_reference/README.md`, then `--push OWNER/NAME --license ID` (creates a private Hub dataset; a person makes it public) |

## Known issues

- **`ONT_LLM=hf` is untested against a reference run.** The backend is unit-tested with a stub; no frozen run uses an open model yet. Provider routing (`auto`) can change which server answers; pin one with `ONT_HF_PROVIDER` for a run that will be frozen.

- **Helix Foundry itself has not been run here.** The `foundry` pipeline reads Helix Foundry's file format and sample with this repo's own Python loader; it does not start the product or HelixDB. `scripts/helix_foundry.sh up` starts the real thing in Docker (several GB of images) and is untested on the machine the reference run was made on, which lacked the disk space.
- **The Datalog evaluator is a fragment:** one variable, one type, comparisons. It reads every rule in the two ontologies here; anything else raises `Unsupported`.
- **The R2RML reader is a fragment:** table names, SQL queries, subject templates, classes, column and template objects (all this mapping uses); no joins between triples maps.
- **Insurance benchmark:** scored on the questions whose reference SQL and SPARQL both run on SQLite and rdflib and return rows; the rest are counted in `left_out`. The data is tiny, so one question moves the accuracy by several points.
- **BIRD:** three of eleven databases, so the dataset card's baseline is comparable, not like-for-like. A generated query is stopped after a fixed budget of SQLite steps and counted wrong.
- **SQL check, rule 1 (no rows):** a heuristic. A correct answer can be empty; the gold queries here never are, but that is a property of this benchmark.
- **Drafted mapping:** scored on Helix Foundry's sample only (6 clean tables, 50 columns); the reference is one reasonable mapping, so a "wrong" column can be a defensible choice. A keyless type (`Plan`) shows no properties in the prompt, so the model cannot name `Plan.name`.
- **Graph networks:** the OGB paper does not state its optimiser, learning rate or epochs; ours are in `parameters_graph.yml`. Three seeds, not ten.
- **DistMult:** one seed, last epoch, one untuned point of the paper's grid. Hits@10 reconciles; MRR is above the published value by more than the tolerance and is reported as a FAIL. Not investigated: other grid points, more seeds, the authors' code.
- **No notebooks or report page yet** (the sibling repos have them). The wiki is generated on every push to `main` (`wiki-sync.yml`); edits made in the wiki are overwritten. Hugging Face publishing of `reference/` is ready (`scripts/publish_reference.py`) but not done: it waits for a licence.
- **GitHub owner:** no remote is configured; CI and hooks are untested on GitHub.
