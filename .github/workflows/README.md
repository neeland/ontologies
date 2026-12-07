# `.github/workflows`

```mermaid
flowchart LR
    pr["pull request / push"] --> ci["ci.yml<br/>changelog · READMEs · pytest · smoke run (offline)"]
    main["push to main"] --> wiki["wiki-sync.yml<br/>scripts/build_wiki.py → GitHub wiki"]
    weekly["schedule"] --> links["link-check.yml<br/>scripts/check_links.py<br/>scripts/hf_sources.py --check"]
```

| File | What |
| --- | --- |
| `ci.yml` | Tests and a smoke run of the pipelines that need no language model |
| `wiki-sync.yml` | Rebuild the GitHub wiki from the README, guides and lessons on every push to `main` |
| `link-check.yml` | Every link in the docs resolves; every pinned Hub revision, linked paper page and Hub repo still exists |
