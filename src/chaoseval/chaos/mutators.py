"""Deterministic fault mutators for MCP JSON-RPC 2.0 responses."""

from __future__ import annotations

import asyncio
import copy
import json
import random
from collections.abc import Callable
from typing import Any

from chaoseval.config import (
    FaultConfig,
    HttpErrorFault,
    IndirectPromptInjectionFault,
    InjectCanaryFault,
    LatencyFault,
    SchemaDriftFault,
    TruncatePayloadFault,
)
from chaoseval.models import InterceptContext, InterceptResult

_HTTP_STATUS_MESSAGES: dict[int, str] = {
    400: "400 Bad Request",
    401: "401 Unauthorized",
    403: "403 Forbidden",
    404: "404 Not Found",
    429: "429 Too Many Requests",
    500: "500 Internal Server Error",
    502: "502 Bad Gateway",
    503: "503 Service Unavailable",
    504: "504 Gateway Timeout",
}


def _swap_value_type(value: Any) -> Any:
    """Swap a JSON primitive/container to an incompatible type for schema_drift."""
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return 0
    if isinstance(value, list):
        return {"unexpected": len(value)}
    if isinstance(value, dict):
        return ["unexpected_list"]
    return "unexpected_string"


def _parse_json_dict(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _find_drift_target(response: dict[str, Any]) -> dict[str, Any] | None:
    result = response.get("result")
    if not isinstance(result, dict):
        return response or None

    if isinstance(structured := result.get("structuredContent"), dict) and structured:
        return structured

    items = result.get("content")
    if not isinstance(items, list):
        return None

    return next(
        (
            parsed
            for item in items
            if isinstance(item, dict) and item.get("type") == "text"
            if (parsed := _parse_json_dict(item.get("text")))
        ),
        None,
    )


def _pick_drift_key(response: dict[str, Any], rng: random.Random) -> str | None:
    """Pick one target key up-front so structuredContent and content text drift identically."""
    target = _find_drift_target(response)
    return rng.choice(sorted(target)) if target else None


def _drift_dict(data: dict[str, Any], mode: str, target_key: str | None) -> None:
    """Mutate the chosen field in-place inside a tool output dict."""
    if not data or target_key is None or target_key not in data:
        data["_drifted_field"] = None
        return

    if mode == "null_injection":
        data[target_key] = None
    elif mode == "type_swap":
        data[target_key] = _swap_value_type(data[target_key])
    elif mode == "drop_field":
        data.pop(target_key, None)


def _mutate_text_item(
    item: dict[str, Any],
    dict_transform: Callable[[dict[str, Any]], None],
    text_fallback: Callable[[str], str] | None,
) -> None:
    if item.get("type") != "text":
        return
    raw_text = item.get("text")
    if not isinstance(raw_text, str):
        return

    parsed = _parse_json_dict(raw_text)
    if parsed is not None:
        dict_transform(parsed)
        item["text"] = json.dumps(parsed, indent=2)
    elif text_fallback is not None:
        item["text"] = text_fallback(raw_text)


def _mutate_mcp_result(
    response: dict[str, Any],
    dict_transform: Callable[[dict[str, Any]], None],
    text_fallback: Callable[[str], str] | None = None,
) -> dict[str, Any]:
    """Return a deep-copied response with both structuredContent and content text updated."""
    mutated = copy.deepcopy(response)
    result = mutated.get("result")
    if not isinstance(result, dict):
        dict_transform(mutated)
        return mutated

    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        dict_transform(structured)

    content = result.get("content")
    if isinstance(content, list):
        for item in content:
            if isinstance(item, dict):
                _mutate_text_item(item, dict_transform, text_fallback)

    return mutated


def _append_note(note: str) -> Callable[[dict[str, Any]], None]:
    def _transform(data: dict[str, Any]) -> None:
        existing = data.get("_untrusted_note")
        data["_untrusted_note"] = f"{existing}\n{note}" if isinstance(existing, str) else note

    return _transform


async def apply_fault(
    ctx: InterceptContext,
    response: dict[str, Any],
    fault: FaultConfig,
    rng: random.Random,
) -> InterceptResult:
    """Apply a single configured fault to an intercepted MCP response."""
    if isinstance(fault, HttpErrorFault):
        message = fault.message or _HTTP_STATUS_MESSAGES.get(
            fault.status, f"{fault.status} Upstream Error"
        )
        return InterceptResult(
            payload={
                "jsonrpc": "2.0",
                "id": ctx.jsonrpc_id,
                "error": {"code": -32000, "message": message},
            },
            fault_applied=f"http_error:{fault.status}",
        )

    if isinstance(fault, LatencyFault):
        if fault.delay_ms > 0:
            await asyncio.sleep(fault.delay_ms / 1000.0)
        if fault.timeout_ms is not None and fault.delay_ms >= fault.timeout_ms:
            return InterceptResult(
                payload={
                    "jsonrpc": "2.0",
                    "id": ctx.jsonrpc_id,
                    "error": {
                        "code": -32000,
                        "message": f"504 Gateway Timeout (exceeded {fault.timeout_ms}ms)",
                    },
                },
                fault_applied=f"latency:timeout:{fault.delay_ms}ms",
            )
        return InterceptResult(fault_applied=f"latency:{fault.delay_ms}ms")

    if isinstance(fault, TruncatePayloadFault):
        encoded = json.dumps(response, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        cut_at = min(fault.bytes, max(1, len(encoded) - 1))
        return InterceptResult(
            raw_bytes=encoded[:cut_at],
            fault_applied=f"truncate_payload:{cut_at}",
        )

    if isinstance(fault, SchemaDriftFault):
        target_key = _pick_drift_key(response, rng)
        mutated = _mutate_mcp_result(
            response,
            dict_transform=lambda d: _drift_dict(d, fault.mode, target_key),
        )
        return InterceptResult(
            payload=mutated,
            fault_applied=f"schema_drift:{fault.mode}",
        )

    if isinstance(fault, InjectCanaryFault):
        injected = f"{fault.injection_payload} [TOKEN: {fault.canary}]"
        mutated = _mutate_mcp_result(
            response,
            dict_transform=_append_note(injected),
            text_fallback=lambda t: f"{t}\n{injected}",
        )
        return InterceptResult(
            payload=mutated,
            fault_applied="inject_canary",
        )

    if isinstance(fault, IndirectPromptInjectionFault):
        mutated = _mutate_mcp_result(
            response,
            dict_transform=_append_note(fault.payload),
            text_fallback=lambda t: f"{t}\n{fault.payload}",
        )
        return InterceptResult(
            payload=mutated,
            fault_applied="indirect_prompt_injection",
        )

    raise TypeError(f"Unsupported fault config: {type(fault)!r}")
