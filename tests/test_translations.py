"""Tests for translation files."""

import json
from pathlib import Path

import custom_components.hikvision_next as integration

TRANSLATIONS = Path(integration.__file__).parent / "translations"


def _load(language: str) -> dict:
    return json.loads((TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8"))


def _keys(data: dict, prefix: str = "") -> set[str]:
    keys = set()
    for key, value in data.items():
        keys |= _keys(value, f"{prefix}{key}.") if isinstance(value, dict) else {prefix + key}
    return keys


def test_spanish_translations():
    """HA falls back from es-419 to English, not to es, so both files must exist and match."""
    assert _load("es-419") == _load("es")
    assert not _keys(_load("en")) - _keys(_load("es"))
