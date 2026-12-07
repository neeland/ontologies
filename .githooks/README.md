# `.githooks`

```mermaid
flowchart LR
    push["git push"] --> hook["pre-push"] --> a["scripts/check_readmes.py"] & b["CHANGELOG.md touched?"]
```

`pre-push` blocks a push if a folder README no longer matches its code or the branch has no
changelog line. Enable once with `scripts/install_hooks.sh`.
