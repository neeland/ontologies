"""One way to ask a language model for a query, with every answer kept on disk.

`ONT_LLM` picks the backend: `claude` (default: the Claude Code CLI in headless mode, with
tools, plugins and settings switched off), `anthropic` (the API, needs `ANTHROPIC_API_KEY`
and the `llm` extra) or `hf` (an open model on Hugging Face Inference Providers, needs
`HF_TOKEN`; name it with `ONT_LLM_MODEL`, e.g. `Qwen/Qwen2.5-Coder-32B-Instruct`).
`ONT_LLM_MODEL` overrides the model named in the parameters, for every arm alike.

Answers are cached in `data/02_intermediate/llm_cache/` under a hash of (model, prompt), so
a run can be repeated without new calls and each generated query can be audited. A model's
answer is not deterministic: a frozen run records the answers it got.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)
CACHE = Path(__file__).resolve().parents[3] / "data" / "02_intermediate" / "llm_cache"
SYSTEM = "You write one query and nothing else."  # the insurance arms; BIRD sends none


def ask(prompt: str, model: str, system: str | None = SYSTEM) -> str:
    """The model's answer to `prompt` (cached). `system=None` sends no system prompt of ours."""
    model = os.environ.get("ONT_LLM_MODEL", model)
    key = "\n".join([model, str(system), prompt])
    path = CACHE / f"{hashlib.sha256(key.encode()).hexdigest()[:24]}.json"
    if path.exists():
        return json.loads(path.read_text())["answer"]
    backend = os.environ.get("ONT_LLM", "claude")
    call = {"anthropic": _anthropic, "hf": _hf}.get(backend, _claude_cli)
    answer = call(prompt, model, system or "")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {"model": model, "backend": backend, "prompt": prompt, "answer": answer}, indent=1
        )
    )
    return answer


def _claude_cli(prompt: str, model: str, system: str) -> str:
    cmd = [
        "claude",
        "-p",
        "--model",
        model,
        "--tools",
        "",
        "--strict-mcp-config",
        "--disable-slash-commands",
        "--setting-sources",
        "",
        "--no-session-persistence",
        "--system-prompt",
        system,
        "--output-format",
        "json",
    ]
    out = subprocess.run(
        cmd, input=prompt, capture_output=True, text=True, timeout=180, cwd=Path.home()
    )
    events = json.loads(out.stdout)
    result = next(e for e in reversed(events) if e.get("type") == "result")
    if result.get("is_error"):
        raise RuntimeError(f"claude CLI failed: {result.get('result')}")
    return result["result"]


def _anthropic(prompt: str, model: str, system: str) -> str:
    import anthropic

    msg = anthropic.Anthropic().messages.create(
        model=model, max_tokens=4096, system=system, messages=[{"role": "user", "content": prompt}]
    )
    return msg.content[0].text


def _hf(prompt: str, model: str, system: str) -> str:
    """Hugging Face Inference Providers (OpenAI-style chat). The model is a Hub repo id; the
    provider is the Hub's default for it unless `ONT_HF_PROVIDER` names one."""
    if "/" not in model:
        raise ValueError(f"ONT_LLM=hf needs a Hub model id in ONT_LLM_MODEL, not {model!r}")
    from huggingface_hub import InferenceClient

    client = InferenceClient(provider=os.environ.get("ONT_HF_PROVIDER", "auto"))
    messages = [{"role": "system", "content": system}] if system else []
    out = client.chat_completion(
        messages + [{"role": "user", "content": prompt}], model=model, max_tokens=4096
    )
    return out.choices[0].message.content


def query_text(answer: str) -> str:
    """The query inside an answer: the last fenced block if there is one (a model asked to
    think first puts its final query last), else all of it."""
    blocks = re.findall(r"```(?:\w+)?\s*\n(.*?)```", answer, re.S)
    return (blocks[-1] if blocks else answer).strip()
