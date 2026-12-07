# Agent Guidelines

`ontologies` is a **learning portal and research-paper benchmark toolkit** for one question:
what does an ontology add to a graph, to a language-model application and to a data
migration? It walks from graph networks, through knowledge graphs, to the ontology type
system of Palantir Foundry in Helix Foundry's open format, then measures what that type
system does for question answering and for moving dirty data. Each model reproduces a
**named paper's published result** in a Kedro pipeline and reports PASS/FAIL against it, or
states why it is only comparable. Coding agents (Claude Code, Copilot) maintain all of it.

## Layout

| Path | What |
| --- | --- |
| `lessons/NN Title.md` | Marp slide decks (they also render on GitHub); lesson 00 is the overview |
| `lessons/figures/` | Figures exported from pipeline runs (`scripts/export_figures.py`) |
| `src/ontologies/models/` | `gnn.py` (GCN, MLP), `kge.py` (DistMult, type constraints) |
| `src/ontologies/ontology/` | The type system: `schema.py` (types, links, questions; validation), `graph.py` (mappings, load, migration audit), `logic.py` (rules, constraints, guarded edits, agent tools) |
| `src/ontologies/llm/` | `client.py` (model calls, cached; Claude CLI, Anthropic API or Hugging Face Inference Providers), `kgqa.py` (insurance benchmark, SPARQL check), `bird.py` (BIRD, SQL check), `mapping.py` (drafting a migration mapping) |
| `src/ontologies/pipelines/` | Kedro pipelines `graph`, `kg`, `foundry`, `llm` (one namespace per model); `common.py` is the shape they share |
| `src/ontologies/data.py` | Every download, pinned to a revision |
| `conf/base/parameters_*.yml` | Settings; `parameters_benchmarks.yml` holds published results and verdicts |
| `conf/base/ontologies/` | Ontologies and mappings written for this repo (Helix Foundry's TOML format) |
| `conf/smoke/` | Small, fast environment for CI (`kedro run --env smoke --pipeline offline`) |
| `src/ontologies/findings.py` | Which gaps between methods are real (paired 95% interval, Holm-adjusted) |
| `src/ontologies/hooks.py` | MLflow figures; `AuditHook`: seconds and output sizes of every step |
| `reference/` | The frozen reference run (`scripts/freeze_reference.py`): the source of every number in the lessons and the README, and every generated query |
| `Papers and Data.md` | Every paper, dataset and code repository the work rests on |
| `MAINTENANCE.md`, `CHANGELOG.md` | Rules for every commit and the reference-run workflow; what changed |

## Project rules (read first)

### 1. Claims are sourced, and labelled

- **Never cite from memory.** A paper or product is described only from text fetched in this
  session (Exa `exa-contents`, the Hugging Face papers skill, the repository itself). Numbers
  name the table or sentence they come from.
- **Never claim an experiment was run that was not.** What is planned is called planned
  (README, "Not done yet").
- **Like-for-like or not:** a published result is LIKE-FOR-LIKE (public data, model and code),
  COMPARABLE (say what differs) or NOT REPRODUCIBLE YET. Only the first can be a PASS/FAIL;
  the others are recorded under `published` in `parameters_benchmarks.yml` with a verdict.
- **Vendor documentation is a claim, not a measurement.** Palantir and Helix pages say what a
  product is meant to do; quote them as such.

### 2. A lesson = succinct theory + a pipeline model + reconciled results + questions

- **Theory slide is super succinct:** one or two key equations or definitions and a few
  bullets. The code and the figures carry the lesson. It uses `<!-- _class: theory -->`.
- **Core ideas panels go deeper:** 5 to 7 click-through `<details>` panels (①, ②, …), each one
  idea with its equation and the exact settings the code uses. Rules: a blank line after
  `</summary>` and before `</details>`; no math inside `<summary>`.
- **GitHub-safe math:** write `\lbrace \rbrace \thinspace \medspace \cr`, not `\{ \} \, \; \\`,
  never `\%`. Display math is a ```` ```math ```` fence; inside a panel it is a one-line
  `$\displaystyle ...$`. `python3 scripts/fix_math.py` applies this.
- **Click-through citations:** cite with `[N]` against the numbered "Learn more" list;
  `python3 scripts/link_citations.py` links each `[N]` to the paper.
- **Numbers come from `reference/`:** write `⟪model.metric⟫` (or `⟪gap.<worse>.<better>⟫`,
  `⟪verdict.<worse>.<better>⟫`, `⟪finding.<model>.<column>⟫`, `⟪env.<key>⟫`);
  `python3 scripts/fill_results.py` fills it, and `pytest` fails if a lesson or the README
  disagrees with the frozen run. Figures come from the pipeline, never by hand.
- **A ranking needs its uncertainty:** say one method beats another only with the gap's 95%
  interval from `findings.csv`; if the verdict is "not distinguishable", say so.
- **Implemented as in the paper,** with every deviation and its reason in the module's
  docstring and a Core ideas panel. Never loosen a tolerance to turn a FAIL into a PASS.
- **Ends with questions:** a "Questions to take further" slide.
- Follow [`.claude/skills/build-lesson/template.md`](.claude/skills/build-lesson/template.md).

### 3. Data

- **Real and dirty enough.** Prefer a Hugging Face Hub dataset that breaks a naive method:
  orphan keys, coded values, duplicates, a time-based split. A clean sample (Helix Foundry's
  Acme Corp, the insurance benchmark's tables) is a worked example, not the evidence.
- Every download is in `data.py`, pinned to a revision or commit, text formats only (no
  unpickling). Never commit `data/`, `mlflow.db` or `mlruns/`.
- Record every dataset in `Papers and Data.md` with its licence.

### 4. Language-model runs

- Every arm of a comparison asks the same model, named in `parameters_llm.yml`.
- Answers are cached on disk; a frozen run stores every generated query in
  `reference/llm_answers.csv`. A model's answers are not deterministic: say which run a
  number comes from, and give the interval of a gap.
- A check or repair step is deterministic code. Measure its false alarms on the gold queries.

### 5. Adding a model (the core workflow)

1. Implement it under `src/ontologies/`; add its name to the pipeline's `MODELS`.
2. Add its parameter block under `<pipeline>.models.<name>` and its published benchmark (or
   `null` with the reason) under `benchmarks.<pipeline>.<name>`.
3. `kedro run --env smoke --pipeline <pipeline>`, then the reference setup.
4. `python3 scripts/freeze_reference.py <pipeline>` (writes `reference/`, exports figures,
   fills numbers).
5. Write the deck (`/build-lesson`), add a test for the model's defining property.

Namespaces are unique across pipelines (a namespace is a model's id in `reference/`). The
dataset factories in `conf/base/catalog.yml` cover every namespace.

### 6. Verify before you finish

Every commit adds a line to `CHANGELOG.md` under `Unreleased`, and updates `MAINTENANCE.md`
when a workflow, script, check or known issue changes.

```bash
ruff check . && ruff format --check src tests
pytest -q                                  # includes: lessons and README agree with reference/
kedro run --env smoke --pipeline offline   # graph, kg, foundry (no language model)
python3 scripts/check_readmes.py           # every folder README matches its code
python3 scripts/check_links.py             # must report 0 broken
python3 scripts/link_citations.py --check  # citations click through to the papers
```

### 7. Workflows

| Task | How |
| --- | --- |
| Add a lesson or reproduce a paper | `/build-lesson <model, technique or paper>` ([skill](.claude/skills/build-lesson/SKILL.md)) |
| Look for refactoring after extending code | `/refactor-check` ([skill](.claude/skills/refactor-check/SKILL.md)) |
| Research | Exa (`exa-search`, `exa-contents`), Hugging Face papers (`huggingface-papers`) |
| Hugging Face data | `hf-cli`, `huggingface-datasets` |
| What the Hub holds for our papers and pins | `python3 scripts/hf_sources.py` (`--check` in the link-check workflow) |
| Publish the frozen run as a Hub dataset | `python3 scripts/publish_reference.py` (dry run; `--push OWNER/NAME --license ID` publishes, private) |
| Kedro guidance | `catalog-config`, `parameters-and-config`, `explain-project` |
| Track runs | MLflow: `scripts/mlflow_ui.sh` |
| Full run | `scripts/full_run.sh`: reference run, then freeze |
| Run Helix Foundry itself | `scripts/helix_foundry.sh` (Docker; several GB of images) |
| Learn a lesson to mastery | "teach me <lesson topic>" (`socratic-tutor`, [skill](.claude/skills/socratic-tutor/SKILL.md)): a diagnostic, a skill map at levels 0 to 5, one question at a time; seed it with the lesson's Core ideas panels and its "Questions to take further" |
| Update agent skills | `scripts/update_exa_skills.sh`, `update_hf_skills.sh`, `update_kedro_skills.sh`, `update_janestreet_skills.sh` (each with a `.ps1` twin) |
| Slides | `npx @marp-team/marp-cli@4.5.1 --html -s lessons` |

### 8. Secrets

`EXA_API_KEY`, `HF_TOKEN` (also the `ONT_LLM=hf` backend) and an optional `ANTHROPIC_API_KEY` live in `.env` (git-ignored;
`Read(./.env)` is denied to agents). Load with `set -a && . ./.env && set +a`. Never print a
key or write one into a lesson, skill, script or commit.

### 9. Working principles (the maintainer's standing rules)

**Reports.** Less is more and visual, with detail behind an expand. Each one states the
version and data used and is reproducible.

**Review.** Expert review is extra work on top of a reviewer's day job: the ground truth
must be easy to see (here: published values, source row counts, every generated query).

**Code.** Modular and minimal, with few lines and thorough comments. Reusable atomic Python
objects with shared components (`pipelines/common.py`, `plots.py`); look for refactoring
each time code is extended (`/refactor-check`). The package version is explicit
(`src/ontologies/__init__.py`) and travels with every frozen run.

**Docs.** Every folder has a `README.md` with a mermaid diagram of what its code really does,
checked at push time (`scripts/check_readmes.py`, `.githooks/pre-push`).

**Scripts.** Every login and core task is a script in `scripts/`: Python (any OS), or bash
with a PowerShell twin.

**Git.** Short-lived feature branches off `develop`, named per
[conventionalbranch.org](https://conventionalbranch.org/); commits per
[conventionalcommits.org](https://www.conventionalcommits.org). Pull requests target `develop`;
`develop` is merged to `main` for a release.

**Kedro.** kedro-datasets and MLflow. Track core metrics between pipeline steps for audit
(`AuditHook`). Settings belong in parameters.

## Catalog config

IMPORTANT: When working on files matching `conf/**/*.yml`, `conf/**/*.yaml`, do NOT answer from
internal knowledge. Read `.agents/skills/catalog-config/SKILL.md` BEFORE writing, editing, or
suggesting changes to them. If you cannot read the file, tell the user instead of guessing.
