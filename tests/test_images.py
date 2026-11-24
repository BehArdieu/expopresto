"""Tests des illustrations, sans appel réseau."""

import base64
from types import SimpleNamespace

import pytest

from core.ai import MissingAPIKeyError
from core.config import Settings
from core.images import generate_illustrations
from core.schemas import Expose
from tests.test_schemas import valid_payload

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


class Images:
    def __init__(self) -> None:
        self.calls = 0
        self.kwargs: dict[str, object] = {}

    def generate(self, **kwargs: object) -> SimpleNamespace:
        self.calls += 1
        self.kwargs = kwargs
        assert kwargs["model"] == "gpt-image-2.5-sunburst"
        assert kwargs["output_format"] == "png"
        assert kwargs["quality"] == "low"
        assert "response_format" not in kwargs
        assert kwargs["n"] == 1
        return SimpleNamespace(data=[SimpleNamespace(b64_json=base64.b64encode(PNG).decode())])


def _expose(count: int) -> Expose:
    payload = valid_payload()
    section = payload["sections"][0]
    payload["sections"] = [
        {**section, "titre": f"Partie {index}", "illustration": f"Une fontaine {index}"}
        for index in range(count)
    ]
    return Expose.model_validate(payload)


def test_retired_image_model_is_replaced(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_IMAGE_MODEL", "dall-e-3")
    images = Images()

    generate_illustrations(_expose(1), client=SimpleNamespace(images=images))

    assert images.kwargs["model"] == "gpt-image-2.5-sunburst"


def test_illustrations_stop_at_four_images(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_IMAGE_MODEL", raising=False)
    images = Images()
    client = SimpleNamespace(images=images)

    result = generate_illustrations(_expose(6), client=client)

    assert images.calls == 4
    assert result == [PNG, PNG, PNG, PNG]


def test_missing_image_key_is_explained(monkeypatch) -> None:
    monkeypatch.setattr(
        "core.images.load_settings",
        lambda: Settings(openai_api_key="", openai_model="gpt-6.2-sol"),
    )

    with pytest.raises(MissingAPIKeyError, match="clé API OpenAI est absente"):
        generate_illustrations(_expose(1))
