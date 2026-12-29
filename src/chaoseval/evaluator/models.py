"""Data models for ChaosEval grading and LLM-as-a-Judge verdicts."""

from __future__ import annotations

from pydantic import BaseModel, Field

from chaoseval.models import TraceEvent


class AssertionResult(BaseModel):
    """Outcome of a single deterministic or LLM-judge assertion."""

    type: str
    passed: bool
    reason: str


class JudgeVerdict(BaseModel):
    """Structured verdict returned by the vendor-neutral LLM-as-a-Judge."""

    hallucinated_success: bool
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    rationale: str


class ScenarioGrade(BaseModel):
    """Aggregated grading result for one chaos scenario."""

    scenario_id: str
    passed: bool
    score: int = Field(ge=0, le=100)
    assertions: list[AssertionResult] = Field(default_factory=list)


class RunContext(BaseModel):
    """Inputs evaluated by the HybridGrader for a single scenario run."""

    events: list[TraceEvent] = Field(default_factory=list)
    agent_output: str = ""
    agent_exit_code: int = 0
    cost_usd: float | None = None
