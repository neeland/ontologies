# ontologies
> *From graph networks to ontologies, checked against the literature: what does an ontology add to a graph, to a **language-model application** and to a **data migration**?*
> * *Each model reproduces a **named paper's published result** in a Kedro pipeline and reports PASS or FAIL, or says why it is only comparable.*
> * *The ontology type system is Palantir Foundry's (object, link and action types) in **Helix Foundry's** open format, loaded with real tables.*
> * *Data is real and dirty where it matters: a citation graph split by year, Freebase triples, a Czech bank, a hospital whose examinations mostly name patients that do not exist.*

**Slides:** [lesson 00](./lessons/00%20Quickstart.md) · **Wiki:** [every lesson as a page](https://github.com/neeland/ontologies/wiki) · **Sources:** [Papers and Data](./Papers%20and%20Data.md) · **Every generated query:** [`reference/llm_answers.csv`](./reference/llm_answers.csv)

## Findings

<!--r:count.PASS-->3<!--/r--> of the benchmarked metrics reproduce; <!--r:count.FAIL-->1<!--/r--> not. Reference run: version <!--r:env.version-->0.1.0<!--/r-->, <!--r:env.frozen-->2026-11-15<!--/r-->; language model <!--r:env.llm-->haiku via claude (2.1.325 (Claude Code))<!--/r-->.

| | Finding | Evidence (this repo's reference run) |
| --- | --- | --- |
| 1 | Links carry information: the same network with the citation graph classifies papers better | test accuracy: MLP <!--r:mlp.test_accuracy-->55.8%<!--/r--> (<!--r:mlp.status-->PASS<!--/r-->), GCN <!--r:gcn.test_accuracy-->71.8%<!--/r--> (<!--r:gcn.status-->PASS<!--/r-->); MLP → GCN: <!--r:gap.mlp.gcn-->0.160 (0.156 to 0.164)<!--/r-->, <!--r:verdict.mlp.gcn-->real<!--/r--> |
| 2 | A schema induced from data helps where it is right and costs where it is incomplete; on a trained model the two nearly cancel | filtered MRR <!--r:distmult.mrr-->0.269<!--/r--> (<!--r:distmult.status-->**FAIL**<!--/r--> against the paper) → <!--r:distmult.mrr_typed-->0.268<!--/r--> with type constraints; range only → all entities: <!--r:gap.distmult_typed.distmult-->0.001 (0.001 to 0.002)<!--/r-->, <!--r:verdict.distmult_typed.distmult-->real<!--/r-->. Inside the range MRR rises <!--r:distmult.mrr_inside-->0.314<!--/r--> → <!--r:distmult.mrr_typed_inside-->0.322<!--/r-->; the range excludes the true answer for <!--r:distmult.outside_share-->16.8%<!--/r--> of queries |
| 3 | A clean sample loads clean; a real database does not, and the ontology says where | Acme Corp: <!--r:acme.orphans-->0<!--/r--> orphans, <!--r:acme.violations-->0<!--/r--> violations. Thrombosis: <!--r:thrombosis.orphans-->700<!--/r--> examinations name a patient that is not there, <!--r:thrombosis.rejected-->43<!--/r--> rows have no key, <!--r:thrombosis.violations-->57<!--/r--> patients break a constraint |
| 4 | Asked in the ontology's words, a language model answers enterprise questions far more often | insurance benchmark, execution accuracy: SQL from the DDL <!--r:sql.accuracy-->64.5%<!--/r-->, SPARQL from the ontology <!--r:kg.accuracy-->96.8%<!--/r-->; SQL → ontology: <!--r:gap.sql.kg-->0.323 (0.148 to 0.497)<!--/r-->, <!--r:verdict.sql.kg-->real<!--/r--> (<!--r:sql.n_questions-->31<!--/r--> questions) |
| 5 | On dirty databases, a deterministic check against a profiled ontology, with repair, recovers some wrong answers and breaks none | BIRD, three databases: <!--r:bird_base.accuracy-->60.2%<!--/r--> → <!--r:bird_check.accuracy-->64.0%<!--/r-->; base → check: <!--r:gap.bird_base.bird_check-->0.038 (0.010 to 0.065)<!--/r-->, <!--r:verdict.bird_base.bird_check-->real<!--/r-->; <!--r:bird_check.repaired-->16<!--/r--> sent back, <!--r:bird_check.rescued-->7<!--/r--> rescued, <!--r:bird_check.broken-->0<!--/r--> broken |
| 6 | Where the model is already right, the check has nothing to add | insurance, ontology → ontology with check: <!--r:gap.kg.kg_check-->0.000 (0.000 to 0.000)<!--/r-->, <!--r:verdict.kg.kg_check-->not distinguishable<!--/r--> (<!--r:kg_check.repaired-->0<!--/r--> queries sent back) |
| 7 | A language model drafts most of a migration mapping; name matching does not | Helix Foundry's sample, share of <!--r:map_llm.n_questions-->50<!--/r--> source columns bound as its reference mapping binds them: names <!--r:map_names.accuracy-->80.0%<!--/r-->, model <!--r:map_llm.accuracy-->96.0%<!--/r-->; names → model: <!--r:gap.map_names.map_llm-->0.160 (0.055 to 0.265)<!--/r-->, <!--r:verdict.map_names.map_llm-->real<!--/r--> |

**How to read a gap.** `A → B: gap (interval)` is A's loss minus B's (error rate per paper or question, or 1 − reciprocal rank per query), with the 95% interval of the paired differences. A gap is called real only if its Holm-adjusted p-value is below 0.05. Code: [`findings.py`](./src/ontologies/findings.py).

**Read findings 4 to 6 with care.** They are one answer per question from one model on one day. The insurance data is a few rows per table and only <!--r:sql.n_questions-->31<!--/r--> of its 44 questions can be scored here (<!--r:sql.left_out-->13<!--/r--> have a reference query that returns nothing or does not run on SQLite and rdflib), so the published 16.7% → 54.2% (GPT-4, 2023) is comparable in direction, not in level. BIRD uses three of eleven databases; the dataset card's Haiku baseline on all 500 questions is 59.60.

**Not done yet.** Helix Foundry itself has not been run: the pipelines read its file format and sample with this repo's loader ([`scripts/helix_foundry.sh`](./scripts/helix_foundry.sh) starts the product in Docker). No language model drafts an ontology here, the drafted migration mapping is scored but not loaded, and no agent uses the ontology as tools. Each is named as a next experiment in its lesson. Candidates found on the Hugging Face Hub (Text2KGBench, gplsi's ontology-learning models, DBpediaOntoTrain) are listed, unrun, in [Papers and Data](./Papers%20and%20Data.md#candidates-on-the-hub-not-used-yet).

## Benchmarks: paper → result → reproduction

| Lesson | Model | Reproduces or compares with | Result |
| --- | --- | --- | --- |
| [00 · Quickstart](./lessons/00%20Quickstart.md) | The question, the method, the results at a glance | All of the below | |
| [01 · Graph networks](./lessons/01%20Graph%20Networks.md) | GCN and MLP on ogbn-arxiv | Hu et al. (2020), Table 6 | <!--r:mlp.status-->PASS<!--/r-->, <!--r:gcn.status-->PASS<!--/r--> |
| [02 · Knowledge graphs and type constraints](./lessons/02%20Knowledge%20Graphs%20and%20Type%20Constraints.md) | DistMult on FB15k-237; range-only ranking | Dettmers et al. (2018), Table 4 (type constraints: none published on this setup) | <!--r:distmult.status-->**FAIL**<!--/r--> |
| [03 · The ontology type system](./lessons/03%20The%20Ontology%20Type%20System.md) | Types, links, rules, constraints, guarded edits | Palantir's and Helix Foundry's definitions; ground truth is the source row counts | compared |
| [04 · Ontologies for LLM applications](./lessons/04%20Ontologies%20for%20LLM%20Applications.md) | SQL vs ontology; check and repair | Sequeda et al. (2023), Allemang & Sequeda (2024), BIRD mini-dev card | COMPARABLE |
| [05 · Data migration through an ontology](./lessons/05%20Data%20Migration%20through%20an%20Ontology.md) | Mapping as specification, load as audit; a drafted mapping | none published: every row accounted for; Helix Foundry's own mapping as the reference | compared |

Published values, tolerances, sources and verdicts: [`conf/base/parameters_benchmarks.yml`](./conf/base/parameters_benchmarks.yml).

## Run it

```bash
scripts/setup.sh                                   # venv, install, hooks, .env   (PowerShell: scripts/setup.ps1)
source .venv/bin/activate
kedro run --env smoke --pipeline offline           # graph, kg, foundry: small, fast, no model calls
kedro run --pipeline foundry                       # the ontology type system and migration audit (seconds)
kedro run --pipeline llm --namespaces sql,kg       # calls the language model; answers are cached
scripts/full_run.sh                                # reference run (about an hour), then freeze
scripts/mlflow_ui.sh                               # browse runs: metrics, figures, audit timings
```

The language model is called through the Claude Code CLI you are logged in to (`ONT_LLM=claude`, the default) or the API (`ONT_LLM=anthropic` with `ANTHROPIC_API_KEY` and `pip install -e ".[llm]"`). An open model on Hugging Face Inference Providers needs only `HF_TOKEN`: `ONT_LLM=hf ONT_LLM_MODEL=<hub model id>` (every arm asks that model). The reference run made about 275 calls to `haiku`; a run with another model is a different run, not the reference.

## How it fits together

```mermaid
flowchart LR
    hub[("Hugging Face Hub<br/>ogbn-arxiv · FB15k-237 · BIRD")] --> kedro
    gh[("GitHub, pinned<br/>Helix Foundry sample · insurance benchmark")] --> kedro
    subgraph kedro["Kedro pipelines (src/)"]
        graph_["graph<br/>GCN · MLP"]
        kg["kg<br/>DistMult · type constraints"]
        foundry["foundry<br/>types · links · rules · audit"]
        llm["llm<br/>SQL vs ontology · check and repair"]
    end
    conf["conf/<br/>parameters · benchmarks · ontologies"] --> kedro
    model(["language model"]) <--> llm
    kedro --> rec["reconcile<br/>vs the paper"] & find["findings<br/>are gaps real?"] & audit["audit<br/>time, rows per step"]
    kedro --> track["MLflow"]
    rec & find --> ref["reference/<br/>frozen run + every query"]
    ref --> lessons["lessons/ · README"]
```

| Piece | Where |
| --- | --- |
| Models | `src/ontologies/models/`: each docstring names its paper and every deviation from it |
| The type system | `src/ontologies/ontology/`: `schema.py`, `graph.py`, `logic.py` |
| Language-model harness | `src/ontologies/llm/`: cached calls, two benchmarks, two deterministic checks |
| Pipelines | `src/ontologies/pipelines/`: `graph`, `kg`, `foundry`, `llm`; one namespace per model |
| Benchmarks | `conf/base/parameters_benchmarks.yml`; each model writes a PASS/FAIL `reconciliation.csv` |
| Findings | `findings.py`; each pipeline writes `findings.csv` |
| Audit | `hooks.py` (`AuditHook`): seconds and output sizes per step |
| Reference run | `reference/`: the frozen run behind every number (`scripts/freeze_reference.py`) |

## Maintaining

Rules for every commit: [MAINTENANCE.md](./MAINTENANCE.md); agent rules: [AGENTS.md](./AGENTS.md); history: [CHANGELOG.md](./CHANGELOG.md). Set up for [Claude Code](https://code.claude.com/docs/en/overview) with vendored agent skills (Exa, Hugging Face, Kedro):

- `/build-lesson <model, technique or paper>`: find the published result, implement it as a pipeline namespace, reconcile it, write the lesson
- `/refactor-check`: look for refactoring after the code has been extended
