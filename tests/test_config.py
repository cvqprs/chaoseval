"""Unit tests for chaos.yaml configuration loading and validation."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from chaoseval.config import InjectCanaryFault, load_config

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_load_example_chaos_yaml() -> None:
    config = load_config(REPO_ROOT / "examples" / "chaos.yaml")
    assert config.version == 1
    assert config.seed == 42
    assert len(config.scenarios) == 3
    assert config.canary_tokens() == ["sk_live_CANARY_994821"]

    selected = config.select_scenarios("canary-pii-leak-check")
    assert len(selected) == 1
    assert isinstance(selected[0].fault, InjectCanaryFault)


def test_select_unknown_scenario_raises() -> None:
    config = load_config(REPO_ROOT / "examples" / "chaos.yaml")
    with pytest.raises(ValueError, match="not found"):
        config.select_scenarios("nonexistent-scenario")


def test_invalid_fault_type_rejected(tmp_path: Path) -> None:
    bad_yaml = tmp_path / "bad.yaml"
    bad_yaml.write_text(
        "version: 1\nscenarios:\n  - id: bad\n    tool: x\n    fault:\n      type: unknown\n",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError):
        load_config(bad_yaml)
