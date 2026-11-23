"""Tests du décodage de réponse, sans appel à l'API."""

import json

import pytest

from core.ai import (
    ExposeRequest,
    InvalidAIResponseError,
    MissingAPIKeyError,
    generate_expose,
    parse_expose,
)
from core.config import Settings
from tests.test_schemas import valid_payload


def _request() -> ExposeRequest:
    return ExposeRequest(
        theme="L'eau",
        audience="Collège",
        duration_minutes=10,
        page_count=4,
        language="Français",
        extra_instructions="",
    )


def test_parse_expose_accepts_raw_json() -> None:
    expose = parse_expose(json.dumps(valid_payload()))
    assert expose.title == "L'eau dans la ville"


def test_parse_expose_strips_markdown_fence_and_rejects_invalid_json() -> None:
    fenced = "```json\n" + json.dumps(valid_payload()) + "\n```"
    assert parse_expose(fenced).sections[0].paragraphs

    with pytest.raises(InvalidAIResponseError, match="JSON valide"):
        parse_expose("Voici l'exposé : pas de JSON.")


def test_parse_expose_explains_a_schema_error() -> None:
    payload = valid_payload()
    del payload["sources"]

    with pytest.raises(InvalidAIResponseError, match="sources"):
        parse_expose(json.dumps(payload))


def test_generate_expose_without_api_key_does_not_call_the_network(monkeypatch) -> None:
    monkeypatch.setattr(
        "core.ai.load_settings",
        lambda: Settings(openai_api_key="", openai_model="gpt-6.2-sol"),
    )

    with pytest.raises(MissingAPIKeyError, match="OPENAI_API_KEY"):
        generate_expose(_request())
