"""Command-line interface for ChaosEval."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Annotated

import typer

from chaoseval import __version__
from chaoseval.chaos import FaultEngine
from chaoseval.config import load_config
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
