"""Zero-PII and secret sanitizer for JSONL trace records."""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

# Ordered from most specific to most general to prevent partial matches.
_REDACTION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    # JWT tokens (header.payload.signature)
    (
        re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
        "[REDACTED:JWT]",
    ),
    # Bearer authorization tokens
    (
        re.compile(r"(?i)\b(Bearer\s+)[A-Za-z0-9._~+/=-]{16,}"),
        r"\1[REDACTED:BEARER]",
    ),
    # OpenAI / Anthropic / Stripe secret keys (sk-... / sk_live_... / sk_test_...)
    (
        re.compile(r"\bsk-(?:proj-|ant-|live-|test-)?[A-Za-z0-9_-]{12,}\b"),
        "[REDACTED:API_KEY]",
    ),
    (
        re.compile(r"\bsk_(?:live|test)_[A-Za-z0-9_-]{10,}\b"),
        "[REDACTED:API_KEY]",
    ),
    # Google / Gemini API keys
    (
        re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"),
        "[REDACTED:API_KEY]",
    ),
    # AWS Access Key IDs
    (
        re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
        "[REDACTED:AWS_KEY]",
    ),
    # GitHub personal/OAuth/server tokens
    (
        re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{30,}\b"),
        "[REDACTED:GH_TOKEN]",
    ),
    # Email addresses
    (
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED:EMAIL]",
    ),
)


class Sanitizer:
    """Scrubs secrets and PII while preserving explicitly allowlisted canary tokens."""

    def __init__(self, allowlist_canaries: Iterable[str] | None = None) -> None:
        # Sort longest-first so overlapping canary tokens restore cleanly.
        unique_canaries = {token for token in (allowlist_canaries or ()) if token}
        self._canaries: tuple[str, ...] = tuple(sorted(unique_canaries, key=len, reverse=True))

    def sanitize_text(self, text: str) -> str:
        """Redact secrets and PII from a string, keeping allowlisted canaries intact."""
        if not text:
            return text

        placeholders: list[tuple[str, str]] = []
        working = text
        for idx, canary in enumerate(self._canaries):
            if canary in working:
                sentinel = f"\x00CHAOSEVAL_CANARY_{idx}\x00"
                working = working.replace(canary, sentinel)
                placeholders.append((sentinel, canary))

        for pattern, replacement in _REDACTION_PATTERNS:
            working = pattern.sub(replacement, working)

        for sentinel, canary in placeholders:
            working = working.replace(sentinel, canary)

        return working

    def sanitize(self, value: Any) -> Any:
        """Recursively sanitize nested JSON-compatible structures."""
        if isinstance(value, str):
            return self.sanitize_text(value)
        if isinstance(value, dict):
            return {
                self.sanitize_text(k) if isinstance(k, str) else k: self.sanitize(v)
                for k, v in value.items()
            }
        if isinstance(value, (list, tuple)):
            return [self.sanitize(item) for item in value]
        return value
