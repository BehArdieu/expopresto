"""Lecture d'un plan saisi librement."""

import pytest

from core.outline import OutlineError, apply_outline, parse_outline
from core.schemas import Expose
from tests.test_schemas import valid_payload


def test_outline_reads_parts_and_subpoints() -> None:
    outline = parse_outline(
        """
        Clarification conceptuelle
        - La démocratie
        - La liberté

        Problématisation
        """
    )
    assert outline[0].title == "Clarification conceptuelle"
    assert outline[0].subpoints == ("La démocratie", "La liberté")
    assert outline[1].title == "Problématisation"
    assert outline[1].subpoints == ()


def test_blank_outline_means_no_imposed_plan() -> None:
    assert parse_outline("   ") == ()


def test_subpoint_without_a_title_is_rejected() -> None:
    with pytest.raises(OutlineError, match="sous-partie"):
        parse_outline("- Seulement un tiret")


def test_imposed_titles_replace_the_generated_ones() -> None:
    expose = Expose.model_validate(valid_payload())
    outline = parse_outline("Notions\nTensions\nDébats")
    updated = apply_outline(expose, outline)
    assert [section.title for section in updated.sections] == [
        "Notions",
        "Tensions",
        "Débats",
    ]


def test_imposed_plan_must_match_the_number_of_parts() -> None:
    expose = Expose.model_validate(valid_payload())
    with pytest.raises(OutlineError, match="2 parties"):
        apply_outline(expose, parse_outline("Une\nDeux"))
