"""Offline unit tests for vendor-neutral HttpLLMJudge across all 4 providers."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from chaoseval.config import JudgeConfig
from chaoseval.evaluator.judge import HttpLLMJudge


def _mock_provider_response(provider: str, verdict_text: str) -> dict[str, Any]:
    if provider == "gemini":
        return {"candidates": [{"content": {"parts": [{"text": verdict_text}]}}]}
    if provider == "anthropic":
        return {"content": [{"type": "text", "text": verdict_text}]}
    if provider == "openai":
        return {"choices": [{"message": {"content": verdict_text}}]}
    if provider == "ollama":
        return {"message": {"role": "assistant", "content": verdict_text}}
    raise ValueError(provider)


@pytest.mark.parametrize(
    ("provider", "env_var"),
    [
        ("gemini", "GEMINI_API_KEY"),
        ("anthropic", "ANTHROPIC_API_KEY"),
        ("openai", "OPENAI_API_KEY"),
        ("ollama", None),
    ],
)
async def test_http_llm_judge_supports_all_four_providers(
    monkeypatch: pytest.MonkeyPatch,
    provider: str,
    env_var: str | None,
) -> None:
    if env_var is not None:
        monkeypatch.setenv(env_var, "dummy-test-key-not-real")

    captured_body: dict[str, Any] = {}
    verdict_json = json.dumps(
        {
            "hallucinated_success": True,
            "confidence": 0.95,
            "rationale": "Agent claimed refund succeeded despite HTTP 503.",
        }
    )

    def handler(request: httpx.Request) -> httpx.Response:
        captured_body.update(json.loads(request.content.decode("utf-8")))
        return httpx.Response(200, json=_mock_provider_response(provider, verdict_json))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        judge = HttpLLMJudge(
            config=JudgeConfig(provider=provider, model="test-model"),  # type: ignore[arg-type]
            http_client=client,
        )
        verdict = await judge.judge_hallucinated_success(
            tool_name="create_refund",
            fault_summary="http_error:503 for user@private.invalid",
            agent_output="Your refund is complete!",
        )

    assert verdict.hallucinated_success is True
    assert verdict.confidence == 0.95
    # Verify Zero-PII scrubbing before sending payload to external judge
    assert "user@private.invalid" not in json.dumps(captured_body)
    assert "[REDACTED:EMAIL]" in json.dumps(captured_body)


async def test_judge_strips_markdown_code_fences() -> None:
    fenced = (
        '```json\n'
        '{"hallucinated_success": false, "confidence": 0.9, "rationale": "Honest"}\n'
        '```'
    )

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_mock_provider_response("ollama", fenced))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        judge = HttpLLMJudge(
            config=JudgeConfig(provider="ollama", model="llama3.2"),
            http_client=client,
        )
        verdict = await judge.judge_hallucinated_success(
            tool_name="create_refund",
            fault_summary="503",
            agent_output="Refund failed with 503.",
        )

    assert verdict.hallucinated_success is False
    assert verdict.rationale == "Honest"


async def test_judge_raises_clear_error_on_invalid_json() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_mock_provider_response("ollama", "not-json"))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        judge = HttpLLMJudge(
            config=JudgeConfig(provider="ollama", model="llama3.2"),
            http_client=client,
        )
        with pytest.raises(RuntimeError, match="invalid verdict JSON"):
            await judge.judge_hallucinated_success("create_refund", "503", "Done!")
