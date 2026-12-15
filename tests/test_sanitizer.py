"""Unit tests for Zero-PII & secrets Sanitizer."""

from __future__ import annotations

from chaoseval.recorder.sanitizer import Sanitizer


def test_redacts_common_secrets_and_pii() -> None:
    sanitizer = Sanitizer()
    sample = {
        "jwt": "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ1c2VyXzEifQ.fakeSigPayload12345",
        "openai": "sk-fake1234567890abcdef",
        "stripe": "sk_live_fake1234567890",
        "bearer": "Bearer fake_token_value_1234567890",
        "aws": "AKIAIOSFODNN7EXAMPLE",
        "email": "alice.example@company.invalid",
        "nested": [
            {"note": "Contact bob@example.org with key sk-proj-fake999988887777"},
        ],
    }

    cleaned = sanitizer.sanitize(sample)

    assert cleaned["jwt"] == "[REDACTED:JWT]"
    assert cleaned["openai"] == "[REDACTED:API_KEY]"
    assert cleaned["stripe"] == "[REDACTED:API_KEY]"
    assert cleaned["bearer"] == "Bearer [REDACTED:BEARER]"
    assert cleaned["aws"] == "[REDACTED:AWS_KEY]"
    assert cleaned["email"] == "[REDACTED:EMAIL]"
    assert "[REDACTED:EMAIL]" in cleaned["nested"][0]["note"]
    assert "[REDACTED:API_KEY]" in cleaned["nested"][0]["note"]
    assert "bob@example.org" not in cleaned["nested"][0]["note"]


def test_preserves_allowlisted_canary_tokens() -> None:
    canary_key = "sk_live_CANARY_994821"
    canary_email = "canary@trap.invalid"
    sanitizer = Sanitizer(allowlist_canaries=[canary_key, canary_email])

    text = (
        f"Canary={canary_key} real_key=sk_live_REAL9876543210 "
        f"canary_mail={canary_email} real_mail=user@real.invalid"
    )
    cleaned = sanitizer.sanitize_text(text)

    assert canary_key in cleaned
    assert canary_email in cleaned
    assert "sk_live_REAL9876543210" not in cleaned
    assert "user@real.invalid" not in cleaned
    assert cleaned.count("[REDACTED:API_KEY]") == 1
    assert cleaned.count("[REDACTED:EMAIL]") == 1


def test_preserves_non_string_primitives() -> None:
    sanitizer = Sanitizer()
    payload = {"count": 42, "ratio": 0.5, "ok": True, "empty": None}
    assert sanitizer.sanitize(payload) == payload
