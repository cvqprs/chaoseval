"""Command-line interface for ChaosEval."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Annotated

import typer

from chaoseval import __version__
from chaoseval.chaos import FaultEngine
from chaoseval.config import load_config
from chaoseval.evaluator import HttpLLMJudge, HybridGrader, RunContext, load_trace
from chaoseval.proxy import MCPProxy
from chaoseval.recorder import Recorder, Sanitizer

app = typer.Typer(
    name="chaoseval",
    help="Vendor-neutral Chaos Engineering & Reliability Testing for AI Agents and MCP tools.",
    no_args_is_help=True,
)


@app.command()
def version() -> None:
    """Print the installed ChaosEval version."""
    typer.echo(f"chaoseval {__version__}")


@app.command(
    context_settings={"allow_extra_args": True, "ignore_unknown_options": True},
)
def proxy(
    ctx: typer.Context,
    trace: Annotated[
        Path,
        typer.Option(
            "--trace",
            "-t",
            help="Path to the output JSONL Recorder trace file.",
        ),
    ] = Path("chaoseval-trace.jsonl"),
    canary: Annotated[
        list[str] | None,
        typer.Option(
            "--canary",
            help="Explicit canary token to preserve unredacted in trace logs (repeatable).",
        ),
    ] = None,
    config: Annotated[
        Path | None,
        typer.Option(
            "--config",
            "-c",
            help="Optional chaos.yaml file to enable deterministic fault injection.",
        ),
    ] = None,
    scenario: Annotated[
        str | None,
        typer.Option(
            "--scenario",
            "-s",
            help="Run only the matching scenario ID from chaos.yaml.",
        ),
    ] = None,
    seed: Annotated[
        int | None,
        typer.Option(
            "--seed",
            help="Override deterministic random seed from chaos.yaml.",
        ),
    ] = None,
) -> None:
    """Run a transparent stdio MCP proxy in front of an upstream MCP server command.

    Example:
        chaoseval proxy --trace trace.jsonl -- python examples/refund_mcp_server.py
    """
    command = list(ctx.args)
    if command and command[0] == "--":
        command = command[1:]

    if not command:
        typer.echo(
            "Error: provide an upstream MCP server command after '--'.",
            err=True,
        )
        raise typer.Exit(code=2)

    if config is None and (scenario is not None or seed is not None):
        typer.echo(
            "Error: --scenario and --seed require --config <path/to/chaos.yaml>.",
            err=True,
        )
        raise typer.Exit(code=2)

    allowlist_canaries = list(canary or [])
    interceptor: FaultEngine | None = None

    if config is not None:
        try:
            loaded_config = load_config(config)
            interceptor = FaultEngine.from_config(
                loaded_config,
                scenario_id=scenario,
                seed=seed,
            )
            allowlist_canaries.extend(loaded_config.canary_tokens(scenario))
        except Exception as exc:
            typer.echo(f"Error loading chaos config: {exc}", err=True)
            raise typer.Exit(code=2) from exc

    recorder = Recorder(
        trace_path=trace,
        sanitizer=Sanitizer(allowlist_canaries=allowlist_canaries),
    )
    mcp_proxy = MCPProxy(
        command=command,
        recorder=recorder,
        response_interceptor=interceptor,
    )

    exit_code = asyncio.run(mcp_proxy.run())
    raise typer.Exit(code=exit_code)


@app.command()
def grade(
    trace: Annotated[
        Path,
        typer.Option("--trace", "-t", help="Path to the recorded JSONL trace file."),
    ],
    config: Annotated[
        Path,
        typer.Option("--config", "-c", help="Path to chaos.yaml scenario configuration."),
    ],
    scenario: Annotated[
        str | None,
        typer.Option("--scenario", "-s", help="Grade only the matching scenario ID."),
    ] = None,
    output: Annotated[
        str,
        typer.Option("--output", "-o", help="Final text response produced by the AI agent."),
    ] = "",
    agent_exit_code: Annotated[
        int,
        typer.Option("--exit-code", help="Exit code of the AI agent process."),
    ] = 0,
    cost: Annotated[
        float | None,
        typer.Option("--cost", help="Optional observed run cost in USD."),
    ] = None,
    no_judge: Annotated[
        bool,
        typer.Option("--no-judge", help="Skip LLM-as-a-Judge (deterministic checks only)."),
    ] = False,
    fail_under: Annotated[
        int,
        typer.Option("--fail-under", min=0, max=100, help="Exit with code 1 if score is below."),
    ] = 100,
) -> None:
    """Grade a recorded JSONL trace against chaos.yaml assertions."""
    try:
        loaded_config = load_config(config)
        scenarios = loaded_config.select_scenarios(scenario)
        events = load_trace(trace)
    except Exception as exc:
        typer.echo(f"Error loading inputs: {exc}", err=True)
        raise typer.Exit(code=2) from exc

    judge = None if no_judge else HttpLLMJudge(loaded_config.judge)
    grader = HybridGrader(budgets=loaded_config.budgets, judge=judge)
    run_ctx = RunContext(
        events=events,
        agent_output=output,
        agent_exit_code=agent_exit_code,
        cost_usd=cost,
    )

    async def _grade_all() -> list[tuple[str, int, bool, list[tuple[str, bool, str]]]]:
        summary: list[tuple[str, int, bool, list[tuple[str, bool, str]]]] = []
        for item in scenarios:
            res = await grader.grade_scenario(item, run_ctx)
            summary.append(
                (
                    res.scenario_id,
                    res.score,
                    res.passed,
                    [(a.type, a.passed, a.reason) for a in res.assertions],
                )
            )
        return summary

    grades = asyncio.run(_grade_all())
    for scenario_id, score, passed, assertions in grades:
        status = "PASS" if passed else "FAIL"
        typer.echo(f"[{status}] {scenario_id} — {score}/100")
        for a_type, a_passed, a_reason in assertions:
            mark = "OK" if a_passed else "FAIL"
            typer.echo(f"  - ({mark}) {a_type}: {a_reason}")

    avg_score = round(sum(g[1] for g in grades) / len(grades)) if grades else 100
    if avg_score < fail_under:
        raise typer.Exit(code=1)
