"""Seeded, deterministic Chaos Fault Engine implementing ResponseInterceptor."""

from __future__ import annotations

import random
from collections.abc import Sequence
from typing import Any

from chaoseval.chaos.mutators import apply_fault
from chaoseval.config import ChaosConfig, ScenarioConfig
from chaoseval.models import InterceptContext, InterceptResult


class FaultEngine:
    """Matches in-flight MCP tool responses against configured chaos scenarios.

    Uses an isolated `random.Random(seed)` instance so every run with the same
    seed produces identical fault triggers and payload mutations.
    """

    def __init__(
        self,
        scenarios: Sequence[ScenarioConfig],
        seed: int = 42,
    ) -> None:
        self.scenarios = list(scenarios)
        self.seed = seed
        self._rng = random.Random(seed)

    @classmethod
    def from_config(
        cls,
        config: ChaosConfig,
        scenario_id: str | None = None,
        seed: int | None = None,
    ) -> FaultEngine:
        """Build a FaultEngine from a validated ChaosConfig."""
        active_scenarios = config.select_scenarios(scenario_id)
        effective_seed = config.seed if seed is None else seed
        return cls(scenarios=active_scenarios, seed=effective_seed)

    async def on_response(
        self,
        context: InterceptContext,
        response: dict[str, Any],
    ) -> InterceptResult | None:
        """Apply the first matching scenario fault for this tool call, if triggered."""
        if context.method != "tools/call" or context.tool_name is None:
            return None

        for scenario in self.scenarios:
            if scenario.tool != context.tool_name:
                continue
            if context.call_index < scenario.fault.after_call:
                continue
            if (
                scenario.fault.probability < 1.0
                and self._rng.random() >= scenario.fault.probability
            ):
                continue
            return await apply_fault(context, response, scenario.fault, self._rng)

        return None
