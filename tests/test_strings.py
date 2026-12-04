"""Tests for translation string layout."""

from __future__ import annotations

import json
from pathlib import Path


def test_options_credentials_strings_exist() -> None:
    """Options credentials step strings live under options.step.credentials."""
    strings_path = (
        Path(__file__).parent.parent
        / "custom_components"
        / "deyecloud"
        / "strings.json"
    )
    strings = json.loads(strings_path.read_text(encoding="utf-8"))
    credentials = strings["options"]["step"]["credentials"]
    assert credentials["title"] == "Update credentials"
    assert "username" in credentials["data"]
    assert "config" not in strings or "credentials" not in strings["config"]["step"]


def test_exceptions_carry_translation_metadata() -> None:
    """Exceptions pass their translation data to HomeAssistantError."""
    from custom_components.deyecloud.exceptions import (
        DeyeCloudApiError,
        DeyeCloudAuthError,
        DeyeCloudConnectionError,
        DeyeCloudNoStationsError,
        DeyeCloudRateLimitError,
    )

    strings = json.loads(
        (
            Path(__file__).parent.parent
            / "custom_components"
            / "deyecloud"
            / "strings.json"
        ).read_text(encoding="utf-8")
    )
    errors = [
        DeyeCloudAuthError("bad"),
        DeyeCloudConnectionError("down"),
        DeyeCloudApiError("oops"),
        DeyeCloudNoStationsError(),
        DeyeCloudRateLimitError(5),
    ]
    for err in errors:
        assert err.translation_domain == "deyecloud"
        assert err.translation_key in strings["exceptions"]
        placeholders = err.translation_placeholders or {}
        message = strings["exceptions"][err.translation_key]["message"]
        for name in placeholders:
            assert "{" + name + "}" in message or name not in message
    assert DeyeCloudApiError("oops").translation_placeholders == {"error": "oops"}


def _flatten(node: object, prefix: str = "") -> set[str]:
    if isinstance(node, dict):
        keys: set[str] = set()
        for key, value in node.items():
            keys |= _flatten(value, f"{prefix}.{key}" if prefix else key)
        return keys
    return {prefix}


def test_en_translations_match_strings() -> None:
    """translations/en.json mirrors strings.json key for key."""
    base = Path(__file__).parent.parent / "custom_components" / "deyecloud"
    strings = json.loads((base / "strings.json").read_text(encoding="utf-8"))
    english = json.loads((base / "translations" / "en.json").read_text("utf-8"))
    assert _flatten(strings) == _flatten(english)
    assert strings == english


def test_other_translations_have_no_unknown_keys() -> None:
    """Every translated key exists in strings.json."""
    base = Path(__file__).parent.parent / "custom_components" / "deyecloud"
    strings = json.loads((base / "strings.json").read_text(encoding="utf-8"))
    for path in (base / "translations").glob("*.json"):
        translated = json.loads(path.read_text(encoding="utf-8"))
        assert _flatten(translated) <= _flatten(strings), path.name
