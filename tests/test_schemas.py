"""Tests de validation du JSON d'exposé."""

import pytest
from pydantic import ValidationError

from core.schemas import Expose


def valid_payload() -> dict:
    return {
        "titre": "L'eau dans la ville",
        "sous_titre": "Comprendre un bien commun",
        "introduction": ["L'eau potable structure la vie urbaine."],
        "sections": [
            {
                "titre": "D'où vient l'eau",
                "paragraphes": ["Les réseaux captent, traitent puis distribuent l'eau."],
                "puces": ["Captage", "Traitement"],
            }
        ],
        "conclusion": ["La gestion de l'eau demande des choix collectifs."],
        "sources": [
            {
                "titre": "Agence de l'eau",
                "url": "https://www.eaufrance.fr",
                "commentaire": "Portail public à consulter pour les données officielles.",
            }
        ],
    }


def test_valid_payload_is_accepted() -> None:
    expose = Expose.model_validate(valid_payload())

    assert expose.title == "L'eau dans la ville"
    assert expose.subtitle == "Comprendre un bien commun"
    assert expose.sections[0].title == "D'où vient l'eau"
    assert expose.sections[0].bullets == ["Captage", "Traitement"]
    assert expose.sources[0].url == "https://www.eaufrance.fr"


def test_missing_required_field_is_rejected() -> None:
    payload = valid_payload()
    del payload["conclusion"]

    with pytest.raises(ValidationError) as caught:
        Expose.model_validate(payload)

    assert any(error["loc"] == ("conclusion",) for error in caught.value.errors())


def test_blank_text_and_unknown_key_are_rejected() -> None:
    blank_title = valid_payload()
    blank_title["titre"] = "   "
    with pytest.raises(ValidationError):
        Expose.model_validate(blank_title)

    extra_key = valid_payload()
    extra_key["auteur"] = "Inconnu"
    with pytest.raises(ValidationError):
        Expose.model_validate(extra_key)


def test_empty_url_is_accepted_and_whitespace_is_stripped() -> None:
    payload = valid_payload()
    payload["sources"][0]["url"] = "  "
    payload["titre"] = "  L'eau  "

    expose = Expose.model_validate(payload)

    assert expose.sources[0].url == ""
    assert expose.title == "L'eau"
