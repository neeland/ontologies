# Papers and Data

Everything the lessons rest on, with what is public. Papers are described only from text
fetched while building the repo (Exa `contents`, the Hugging Face papers API); numbers name
their table or sentence in
[`conf/base/parameters_benchmarks.yml`](./conf/base/parameters_benchmarks.yml).

Each paper links its [Hugging Face paper page](https://huggingface.co/papers) where the Hub
has one: it lists the Hub datasets, models and Spaces that cite the paper.
`python3 scripts/hf_sources.py` prints, for every paper and every pinned Hub dataset, what the
Hub holds today (pins that still resolve, row counts, what cites each paper).

## Papers

| # | Paper | Hub page | Used for | Lesson |
| --- | --- | --- | --- | --- |
| 1 | Kipf & Welling (2017). Semi-Supervised Classification with Graph Convolutional Networks. [arXiv:1609.02907](https://arxiv.org/abs/1609.02907) | [hf.co/papers/1609.02907](https://huggingface.co/papers/1609.02907) | The GCN layer and its renormalisation trick | 01 |
| 2 | Hu, Fey, Zitnik, Dong, Ren, Liu, Catasta & Leskovec (2020). Open Graph Benchmark: Datasets for Machine Learning on Graphs. [arXiv:2005.00687](https://arxiv.org/abs/2005.00687) | [hf.co/papers/2005.00687](https://huggingface.co/papers/2005.00687) | ogbn-arxiv, its time-based split, and Table 6 (MLP 55.50, GCN 71.74) | 01 |
| 3 | Dettmers, Minervini, Stenetorp & Riedel (2018). Convolutional 2D Knowledge Graph Embeddings. [arXiv:1707.01476](https://arxiv.org/abs/1707.01476) | [hf.co/papers/1707.01476](https://huggingface.co/papers/1707.01476) | 1-N scoring and Table 4 (DistMult on FB15k-237: MRR .241) | 02 |
| 4 | Krompaß, Baier & Tresp (2015). Type-Constrained Representation Learning in Knowledge Graphs. [arXiv:1508.02593](https://arxiv.org/abs/1508.02593) | not indexed | Type constraints from observed triples (the local closed-world assumption). Named as the idea's origin; no number from it is used | 02 |
| 5 | Sequeda, Allemang & Jacob (2023). A Benchmark to Understand the Role of Knowledge Graphs on Large Language Model's Accuracy for Question Answering on Enterprise SQL Databases. [arXiv:2311.07509](https://arxiv.org/abs/2311.07509) | [hf.co/papers/2311.07509](https://huggingface.co/papers/2311.07509) | The insurance benchmark, its SQL prompt and scoring, Table 1 (16.7% → 54.2%) | 04 |
| 6 | Allemang & Sequeda (2024). Increasing the LLM Accuracy for Question Answering: Ontologies to the Rescue! [arXiv:2405.11706](https://arxiv.org/abs/2405.11706) | [hf.co/papers/2405.11706](https://huggingface.co/papers/2405.11706) | The ontology-based query check and repair (72.55%) | 04 |
| 7 | Li et al. (2023). Can LLM Already Serve as A Database Interface? A BIg Bench for Large-Scale Database Grounded Text-to-SQLs. [arXiv:2305.03111](https://arxiv.org/abs/2305.03111) | [hf.co/papers/2305.03111](https://huggingface.co/papers/2305.03111) | BIRD; this repo uses the mini-dev release and its dataset card's baseline table | 04 |

## Product documentation (claims about a product, not measurements)

| Source | Used for |
| --- | --- |
| [Palantir Foundry: Ontology overview](https://www.palantir.com/docs/foundry/ontology/overview) and [Core concepts](https://www.palantir.com/docs/foundry/ontology/core-concepts) | The definitions of object type, property, link type, action type, function and interface (lesson 03) |
| [Helix Foundry](https://github.com/HelixDB/helix-foundry) at commit `a758e3a` (Apache 2.0): `README.md`, `backend/ontology/ontology.go`, `backend/sample/acme.json`, `local/acme/acme.sql` | The open ontology format, its validator's rules and the Acme Corp sample (lessons 03, 05) |

### Palantir's own code, to go further

Read from each repository's README on GitHub on 2026-12-07; none of it is run here (each needs
a Foundry stack). Like the documentation above, these say what the product does, not what it
measures.

| Repository | What its README says | Read it for |
| --- | --- | --- |
| [`palantir/osdk-ts`](https://github.com/palantir/osdk-ts) | "A TypeScript library for interacting with Palantir's Ontology" (`@osdk/client`, `@osdk/api`, `@osdk/foundry-sdk-generator`); docs at [palantir.github.io/osdk-ts](https://palantir.github.io/osdk-ts/) | How object, link and action types become a typed client generated from one ontology |
| [`palantir/foundry-platform-python`](https://github.com/palantir/foundry-platform-python) | "The official Python SDK for the Foundry API"; its Ontology services "surface endpoints for interacting with Ontological resources such as object types, link types, and action types" | `docs/v2/Ontologies/`: one page per resource (ObjectType, ActionType, OntologyInterface, OntologyValueType, OntologyTransaction, ...), the closest public specification of the type system |
| [`palantir/ontology-starter-react-app`](https://github.com/palantir/ontology-starter-react-app) | "A simple skeleton application to get you started on React/TypeScript development on top of the Ontology SDK in Foundry" | An application built on objects instead of tables |
| [`palantir/foundry-platform-typescript`](https://github.com/palantir/foundry-platform-typescript) | "The official TypeScript library for the Foundry API" | The same endpoints without a generated SDK |

## Data

| Dataset | Where | Revision | Licence | What is dirty or hard about it |
| --- | --- | --- | --- | --- |
| ogbn-arxiv | Hub: [`genghaobuaa/ogbn-arxiv`](https://huggingface.co/datasets/genghaobuaa/ogbn-arxiv) (the OGB release's CSV files) | `88c49bc4` | Apache 2.0 (the mirror's card) | 169,343 papers, 1,166,243 citations, 40 classes; train on papers until 2017 and test on 2019 onwards, so the test set drifts |
| FB15k-237 | Hub: [`KGraph/FB15k-237`](https://huggingface.co/datasets/KGraph/FB15k-237) | `c7368ccc` | CC BY 4.0 | 14,541 Freebase entities, 237 relations, inverse relations removed so a model cannot copy the answer |
| BIRD mini-dev | Hub: [`birdsql/bird_mini_dev`](https://huggingface.co/datasets/birdsql/bird_mini_dev) | `5b256b5a` | CC BY-SA 4.0 | 500 questions, 460 rated challenging, each needing evidence about what values mean |
| BIRD databases | Hub: [`birdsql/bird-critic-1.0-sqlite`](https://huggingface.co/datasets/birdsql/bird-critic-1.0-sqlite) (`thrombosis_prediction`, `formula_1`, `financial`) | `af2b1c3e` | CC BY-SA 4.0 | Real records: a Czech bank with a million transactions and Czech codes, Formula 1 with 15 tables, a hospital whose examinations mostly name patients that are not in the patient table |
| Chat with your Data benchmark | GitHub: [`datadotworld/cwd-benchmark-data`](https://github.com/datadotworld/cwd-benchmark-data) | `0b75eb6` | Apache 2.0 | A 13-table slice of the OMG Property and Casualty model with an OWL ontology and R2RML mapping; small and clean (228 triples), so some reference queries return nothing here |
| Acme Corp | GitHub: Helix Foundry's sample | `a758e3a` | Apache 2.0 | Made up and clean: the worked example, not the evidence |

Not on the Hub: the insurance benchmark and Helix Foundry's sample are read from GitHub at a
pinned commit, because they are the sources the papers and the product ship.

## Candidates on the Hub (not used yet)

Read from the Hub API on 2026-12-07; nothing here has been run. Each would be a new lesson
(`/build-lesson`), with its published result reconciled before any claim is made.

| Resource | What the Hub says it is | Licence | Why it fits | What stands in the way |
| --- | --- | --- | --- | --- |
| Mihindukulasooriya, Tiwari, Enguix & Lata (2023). Text2KGBench: A Benchmark for Ontology-Driven Knowledge Graph Generation from Text. [arXiv:2308.02357](https://arxiv.org/abs/2308.02357), [hf.co/papers/2308.02357](https://huggingface.co/papers/2308.02357) | The abstract: "Given an input ontology and a set of sentences, the task is to extract facts from the text while complying with the given ontology"; two datasets (Wikidata-TekGen, 10 ontologies and 13,474 sentences; DBpedia-WebNLG, 19 ontologies and 4,860 sentences), seven metrics for "fact extraction performance, ontology conformance, and hallucinations", baselines Vicuna-13B and Alpaca-LoRA-13B | to check at the source | What an ontology adds to a language model's output, measured as conformance (lessons 03, 04) | Its data is not on the Hub (no dataset cites the paper); it would be read from the authors' release at a pinned commit |
| gplsi, [Ontology Learning Models and Datasets](https://huggingface.co/collections/gplsi/ontology-learning-models-and-datasets) (collection) | "Llama and Gemma checkpoints on ontologies for ontology-to-ontology generation and taxonomy discovery in MatOnto and OBI": ten 1B to 4B models and five datasets | per repo (Gemma models: `gemma`) | A model trained on ontologies, against a general model, on taxonomy discovery | No Inference Provider serves these models, so they would run locally (`transformers`); no paper is linked to check a published number against |
| [`gplsi/DBpediaOntoTrain`](https://huggingface.co/datasets/gplsi/DBpediaOntoTrain) | Its card: "1,766 OWL ontologies in Turtle format, extracted from DBpedia Archivo", each with quality metrics (property density, non-taxonomic relations, a quality score) | CC BY 4.0 | Real, uneven ontologies to stress the type system's validator and loader (lesson 03) | OWL, not Helix Foundry's TOML: needs a converter; the Dataset Viewer does not serve it |

