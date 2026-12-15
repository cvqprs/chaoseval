"""ChaosEval — Chaos Engineering & Reliability Testing for AI Agents and MCP tools."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("chaoseval")
except PackageNotFoundError:
    __version__ = "0.1.0.dev0"
