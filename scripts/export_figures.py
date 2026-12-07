#!/usr/bin/env python3
"""Copy the figures the lessons use from the latest pipeline run into lessons/figures/.

Run after a reference run (`kedro run`) so slides always show real, reproducible output.
"""

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "data" / "08_reporting"
OUT = ROOT / "lessons" / "figures"

FIGURES = {
    "01-accuracy.png": "graph/comparison/accuracy.png",
    "01-training.png": "graph/gcn/figures/training.png",
    "02-mrr.png": "kg/comparison/mrr.png",
    "02-gaps.png": "kg/comparison/gaps.png",
    "03-defects.png": "foundry/comparison/defects.png",
    "03-audit-thrombosis.png": "foundry/thrombosis/figures/audit.png",
    "04-accuracy.png": "llm/comparison/accuracy.png",
    "04-gaps.png": "llm/comparison/gaps.png",
    "04-bird-by-database.png": "llm/bird_check/figures/by_group.png",
}


def main(pipelines: list[str] | None = None) -> None:
    """Copy the figures of the given report folders (default: all of them)."""
    OUT.mkdir(parents=True, exist_ok=True)
    missing = []
    wanted = {d: s for d, s in FIGURES.items() if not pipelines or s.split("/")[0] in pipelines}
    for dst, src in wanted.items():
        s = R / src
        if s.exists():
            shutil.copy2(s, OUT / dst)
        else:
            missing.append(src)
    print(f"Copied {len(wanted) - len(missing)} figures to {OUT}")
    for m in missing:
        print("missing (run the pipeline first):", m)


if __name__ == "__main__":
    main()
