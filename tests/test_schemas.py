"""Tests de validation du JSON d'exposé."""

import pytest
from pydantic import ValidationError

from core.schemas import Expose


def valid_payload() -> dict:
    return {
        "titre": "L'eau dans la ville",
        "sous_titre": "Comprendre un bien commun",
        "introduction": ["L'eau potable structure la vie urbaine."],
        "notes_introduction": ["Ouvrir avec une question."],
        "sections": [
            {
                "titre": "D'où vient l'eau",
                "paragraphes": ["Les réseaux captent, traitent puis distribuent l'eau."],
                "puces": ["Captage", "Traitement"],
                "notes": ["Montrer le schéma du réseau."],
            },
            {
                "titre": "À quoi sert-elle",
                "paragraphes": ["Elle sert à boire, à se laver et à produire."],
                "puces": ["Usage domestique"],
                "notes": ["Donner un exemple du quotidien."],
            },
            {
                "titre": "Comment la préserver",
                "paragraphes": ["Réduire les fuites change déjà le bilan."],
                "puces": ["Réparer"],
                "notes": ["Terminer sur un geste concret."],
            },
        ],
        "conclusion": ["La gestion de l'eau demande des choix collectifs."],
        "notes_conclusion": ["Revenir sur l'idée principale."],
        "questions_public": [
            "D'où vient l'eau de notre ville ?",
            "Que faire en cas de sécheresse ?",
            "Qui décide des investissements ?",
        ],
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
    assert len(expose.sections) == 3
    assert len(expose.audience_questions) == 3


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


def test_wrong_types_and_missing_url_are_rejected() -> None:
    numeric_title = valid_payload()
    numeric_title["titre"] = 12
    with pytest.raises(ValidationError):
        Expose.model_validate(numeric_title)

    missing_url = valid_payload()
    del missing_url["sources"][0]["url"]
    with pytest.raises(ValidationError) as caught:
        Expose.model_validate(missing_url)

    assert any(error["loc"] == ("sources", 0, "url") for error in caught.value.errors())


def test_control_characters_are_removed() -> None:
    payload = valid_payload()
    payload["titre"] = "Eau\x00 vive"
    payload["sections"][0]["puces"] = ["Cap\x01tage"]

    expose = Expose.model_validate(payload)

    assert expose.title == "Eau vive"
    assert expose.sections[0].bullets == ["Captage"]


def test_structure_bounds_are_enforced() -> None:
    one_section = valid_payload()
    one_section["sections"] = one_section["sections"][:1]
    assert len(Expose.model_validate(one_section).sections) == 1

    empty_sections = valid_payload()
    empty_sections["sections"] = []
    with pytest.raises(ValidationError):
        Expose.model_validate(empty_sections)

    too_many_parts = valid_payload()
    too_many_parts["sections"] = too_many_parts["sections"] * 3
    with pytest.raises(ValidationError):
        Expose.model_validate(too_many_parts)

    too_many_bullets = valid_payload()
    too_many_bullets["sections"][0]["puces"] = [f"Point {index}" for index in range(9)]
    with pytest.raises(ValidationError):
        Expose.model_validate(too_many_bullets)

    two_questions = valid_payload()
    two_questions["questions_public"] = two_questions["questions_public"][:2]
    with pytest.raises(ValidationError):
        Expose.model_validate(two_questions)


def test_empty_url_is_accepted_and_whitespace_is_stripped() -> None:
    payload = valid_payload()
    payload["sources"][0]["url"] = "  "
    payload["titre"] = "  L'eau  "

    expose = Expose.model_validate(payload)

    assert expose.sources[0].url == ""
    assert expose.title == "L'eau"
