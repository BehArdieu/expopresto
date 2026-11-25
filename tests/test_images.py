"""Tests des illustrations, sans appel réseau."""

import base64
import json

import pytest

from core.images import _http_get, _search_terms, fetch_illustrations
from core.schemas import Expose
from tests.test_schemas import valid_payload

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def _expose(count: int) -> Expose:
    payload = valid_payload()
    section = payload["sections"][0]
    payload["sections"] = [
        {**section, "titre": f"Partie {index}"}
        for index in range(count)
    ]
    return Expose.model_validate(payload)


def _page(index: int, license_name: str, address: str, mime: str = "image/png") -> dict:
    return {
        "index": index,
        "title": f"File:Photo_{index}.png",
        "imageinfo": [
            {
                "mime": mime,
                "thumburl": address,
                "extmetadata": {
                    "LicenseShortName": {"value": license_name},
                    "Artist": {"value": "<a href='https://example.com'>Auteur</a>"},
                },
            }
        ],
    }


def test_fetch_keeps_a_free_image_and_skips_a_restricted_one(monkeypatch) -> None:
    commons = "https://upload.wikimedia.org/wikipedia/commons/thumb/photo.png"
    payload = {
        "query": {
            "pages": {
                "1": _page(1, "CC BY-NC 4.0", "https://upload.wikimedia.org/wikipedia/commons/restricted.png"),
                "2": _page(2, "CC BY-SA 4.0", commons),
            }
        }
    }
    calls: list[str] = []

    def fake_get(url: str) -> bytes:
        calls.append(url)
        if url.startswith("https://commons.wikimedia.org/"):
            return json.dumps(payload).encode()
        assert url == commons
        return PNG

    monkeypatch.setattr("core.images._http_get", fake_get)
    images, warnings = fetch_illustrations(_expose(1))

    assert warnings == []
    assert images[0] is not None
    assert images[0].content == PNG
    assert "CC BY-SA 4.0" in images[0].credit
    assert "Auteur" in images[0].credit
    assert "example.com" not in images[0].credit
    assert len(calls) == 2


def test_missing_image_is_reported_without_failing(monkeypatch) -> None:
    monkeypatch.setattr(
        "core.images._http_get",
        lambda url: json.dumps({"query": {}}).encode(),
    )

    images, warnings = fetch_illustrations(_expose(1))

    assert images == [None]
    assert warnings == ["Aucune image libre trouvée pour « Partie 0 » sur Wikimedia Commons."]


def test_search_stops_after_four_sections(monkeypatch) -> None:
    calls = 0

    def fake_get(url: str) -> bytes:
        nonlocal calls
        calls += 1
        return json.dumps({"query": {}}).encode()

    monkeypatch.setattr("core.images._http_get", fake_get)
    expose = _expose(6)
    images, warnings = fetch_illustrations(expose)

    assert calls == 4 * len(_search_terms(expose.sections[0], expose))
    assert images == [None, None, None, None]
    assert len(warnings) == 4


def test_address_outside_wikimedia_is_ignored(monkeypatch) -> None:
    payload = {
        "query": {
            "pages": {
                "1": _page(1, "Public domain", "https://example.com/photo.png"),
            }
        }
    }

    def fake_get(url: str) -> bytes:
        if "example.com" in url:
            raise ValueError("adresse refusée")
        return json.dumps(payload).encode()

    monkeypatch.setattr("core.images._http_get", fake_get)
    images, warnings = fetch_illustrations(_expose(1))

    assert images == [None]
    assert warnings[0].startswith("Aucune image libre")


def test_a_sentence_title_is_searched_by_its_longest_word() -> None:
    expose = _expose(1)
    section = expose.sections[0].model_copy(
        update={
            "title": "Introduction à la photosynthèse",
            "bullets": [],
            "paragraphs": ["Ok."],
        }
    )
    expose = expose.model_copy(update={"title": "Les plantes", "sections": [section]})

    terms = _search_terms(section, expose)

    assert terms[0] == "photosynthèse"
    assert "introduction" in terms
    assert all("introduction à" not in term for term in terms)


def test_http_get_refuses_a_foreign_address() -> None:
    with pytest.raises(ValueError, match="adresse refusée"):
        _http_get("https://example.com/photo.png")
