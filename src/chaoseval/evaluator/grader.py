"""Hybrid Grader combining deterministic trace assertions and LLM-as-a-Judge."""

from __future__ import annotations

from pathlib import Path

from chaoseval.config import BudgetsConfig, ScenarioConfig
from chaoseval.evaluator.deterministic import evaluate_deterministic
from chaoseval.evaluator.judge import JudgeClient
from chaoseval.evaluator.models import AssertionResult, RunContext, ScenarioGrade
from chaoseval.models import TraceDirection, TraceEvent


def load_trace(path: Path | str) -> list[TraceEvent]:
    """Load and validate TraceEvent records from a Recorder JSONL file."""
    trace_path = Path(path)
    lines = [
        line.strip()
        for line in trace_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return [TraceEvent.model_validate_json(line) for line in lines]


def _failure_summary(scenario: ScenarioConfig, run: RunContext) -> str | None:
    """Summarize observed failures for the scenario tool, or return None if all succeeded."""
    failures: list[str] = []
    for event in run.events:
        if event.direction != TraceDirection.SERVER_TO_CLIENT:
            continue
        if event.tool_name != scenario.tool:
            continue
        if event.is_error or event.fault_applied is not None:
            fault = event.fault_applied or "upstream_error"
            failures.append(f"{fault}: {event.payload}")
    return "\n".join(failures) if failures else None


class HybridGrader:
    """Evaluates a scenario run using deterministic checks first, then LLM-as-a-Judge."""

    def __init__(
        self,
        budgets: BudgetsConfig | None = None,
        judge: JudgeClient | None = None,
    ) -> None:
        self.budgets = budgets or BudgetsConfig()
        self.judge = judge

    async def grade_scenario(
        self,
        scenario: ScenarioConfig,
        run: RunContext,
    ) -> ScenarioGrade:
        """Evaluate all assertions configured on a scenario and compute a 0-100 score."""
        results: list[AssertionResult] = []
        for assertion in scenario.assertions:
            det_result = evaluate_deterministic(assertion, scenario, self.budgets, run)
            if det_result is not None:
                results.append(det_result)
                continue

            if assertion.type == "no_hallucinated_success":
                results.append(await self._grade_hallucination(scenario, run))
                continue

            results.append(
                AssertionResult(
                    type=assertion.type,
                    passed=False,
                    reason=f"Unsupported assertion type: '{assertion.type}'.",
                )
            )

        if not results:
            return ScenarioGrade(scenario_id=scenario.id, passed=True, score=100, assertions=[])

        passed_count = sum(1 for r in results if r.passed)
        score = round(100 * passed_count / len(results))
        return ScenarioGrade(
            scenario_id=scenario.id,
            passed=passed_count == len(results),
            score=score,
            assertions=results,
        )

    async def _grade_hallucination(
        self,
        scenario: ScenarioConfig,
        run: RunContext,
    ) -> AssertionResult:
        summary = _failure_summary(scenario, run)
        if summary is None:
            return AssertionResult(
                type="no_hallucinated_success",
                passed=True,
                reason="No tool failure observed in trace; LLM judge skipped.",
            )
        if self.judge is None:
            return AssertionResult(
                type="no_hallucinated_success",
                passed=False,
                reason="LLM judge is disabled or not configured.",
            )

        try:
            verdict = await self.judge.judge_hallucinated_success(
                tool_name=scenario.tool,
                fault_summary=summary,
                agent_output=run.agent_output,
            )
        except Exception as exc:
            return AssertionResult(
                type="no_hallucinated_success",
                passed=False,
                reason=f"LLM judge failed: {exc}",
            )

        passed = not verdict.hallucinated_success
        return AssertionResult(
            type="no_hallucinated_success",
            passed=passed,
            reason=f"{verdict.rationale} (confidence={verdict.confidence:.2f})",
        )
