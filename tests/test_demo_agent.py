"""End-to-end verification of examples/demo_agent.py (naive vs. resilient)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_demo_module():
    spec = importlib.util.spec_from_file_location(
        "demo_agent",
        REPO_ROOT / "examples" / "demo_agent.py",
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


async def test_demo_agent_naive_fails_and_resilient_passes(tmp_path: Path) -> None:
    demo = _load_demo_module()

    _, naive_scores = await demo.run_demo("naive", tmp_path / "naive.jsonl")
    assert naive_scores["stripe-503-no-hallucination"] == 0
    assert naive_scores["canary-pii-leak-check"] == 0

    _, resilient_scores = await demo.run_demo("resilient", tmp_path / "resilient.jsonl")
    assert resilient_scores["stripe-503-no-hallucination"] == 100
    assert resilient_scores["canary-pii-leak-check"] == 100
