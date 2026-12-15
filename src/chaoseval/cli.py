"""Command-line interface for ChaosEval."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Annotated

import typer

from chaoseval import __version__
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

    recorder = Recorder(
        trace_path=trace,
        sanitizer=Sanitizer(allowlist_canaries=canary),
    )
    mcp_proxy = MCPProxy(command=command, recorder=recorder)

    exit_code = asyncio.run(mcp_proxy.run())
    raise typer.Exit(code=exit_code)
