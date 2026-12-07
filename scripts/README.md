# `scripts`

Every core task as a script: Python on any OS, or bash with a PowerShell twin.

```mermaid
flowchart LR
    setup["setup.sh / setup.ps1"] --> run["full_run.sh / full_run.ps1<br/>kedro run"]
    run --> freeze["freeze_reference.py"] --> export["export_figures.py"] & fill["fill_results.py"]
    fill --> docs["lessons · README"] --> wikib["build_wiki.py<br/>GitHub wiki"]
    checks["check_readmes.py · check_links.py<br/>link_citations.py · fix_math.py"] --> docs
    hooks["install_hooks.sh / install_hooks.ps1"] --> checks
    tools["login.sh / login.ps1 · mlflow_ui.sh / mlflow_ui.ps1<br/>helix_foundry.sh / helix_foundry.ps1"]
    hub["hf_sources.py<br/>Hub: pins, papers, links"] --> paperdoc["Papers and Data.md"]
    freeze --> publish["publish_reference.py<br/>reference/ as a Hub dataset"]
    skills["update_exa_skills.sh / .ps1 · update_hf_skills.sh / .ps1<br/>update_kedro_skills.sh / .ps1 · update_janestreet_skills.sh / .ps1"]
```

| Script | What |
| --- | --- |
| `setup.sh`, `setup.ps1` | Virtual environment, install, git hooks, `.env` |
| `full_run.sh`, `full_run.ps1` | The reference run, then freeze |
| `freeze_reference.py` | Copy a reference run into `reference/`, then export figures and fill numbers |
| `export_figures.py` | Copy the lessons' figures from the latest run |
| `fill_results.py` | Fill every number in the lessons and README from `reference/`; `--check` in CI |
| `build_wiki.py` | The GitHub wiki from the README, guides and lessons (run by `wiki-sync.yml`) |
| `check_readmes.py` | Every folder README matches its code |
| `check_links.py` | Every link in the docs resolves |
| `link_citations.py` | `[N]` citations link to the "Learn more" list |
| `fix_math.py` | GitHub-safe math in the lessons |
| `install_hooks.sh`, `install_hooks.ps1` | Enable `.githooks/` |
| `hf_sources.py` | What the Hugging Face Hub holds for every paper and pinned dataset; `--check` in CI |
| `publish_reference.py` | Card and upload of `reference/` as a Hub dataset (dry run unless `--push`) |
| `login.sh`, `login.ps1` | Hugging Face and Claude Code logins |
| `mlflow_ui.sh`, `mlflow_ui.ps1` | Browse runs |
| `helix_foundry.sh`, `helix_foundry.ps1` | Run Helix Foundry itself in Docker |
| `update_exa_skills.sh`, `update_exa_skills.ps1`, `update_hf_skills.sh`, `update_hf_skills.ps1`, `update_kedro_skills.sh`, `update_kedro_skills.ps1`, `update_janestreet_skills.sh`, `update_janestreet_skills.ps1` | Re-vendor agent skills (Jane Street's pinned to a commit) |
