# Changelog

One line per change, newest first, under `Unreleased` until a release. Say which published
numbers moved and why. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## Unreleased

- ci: the GitHub wiki, built from the README, guides and lessons by `scripts/build_wiki.py`
  (ported from deep-actuarial-science) on every push to `main` (`wiki-sync.yml`).

- feat: Hugging Face. `ONT_LLM=hf` asks an open model on Inference Providers (`HF_TOKEN`,
  `ONT_LLM_MODEL`); `scripts/hf_sources.py` reports what the Hub holds for every paper and
  pinned dataset (`--check` weekly in the link-check workflow);
  `scripts/publish_reference.py` builds a Hub dataset card for `reference/` and publishes it
  (private) only with `--push` and a chosen licence; papers link their hf.co/papers pages in
  `Papers and Data.md` and the lessons; Text2KGBench and gplsi's ontology-learning collection
  recorded as unrun candidates. No published number moved.
- feat: Jane Street's `socratic-tutor` skill (MIT) vendored at commit `45a7e47` with
  `scripts/update_janestreet_skills.sh` / `.ps1`, to learn a lesson to mastery; Palantir's
  own SDK repositories listed in `Papers and Data.md` as reading for going further.

- feat: first version. Pipelines `graph` (GCN on ogbn-arxiv), `kg` (DistMult and type
  constraints on FB15k-237), `foundry` (the ontology type system in Helix Foundry's format,
  loaded with Acme Corp and BIRD's thrombosis database, with a migration audit) and `llm`
  (the insurance benchmark with an ontology-based SPARQL check, and BIRD with an
  ontology-based SQL check, and a drafted migration mapping scored against Helix Foundry's
  own); lessons 00 to 05; the first frozen reference run.
