"""Modèles Pydantic du JSON renvoyé par l'IA."""

import re
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

# XML 1.0 refuse NULL et la plupart des caractères de contrôle.
_ILLEGAL_XML_CHARS = re.compile(
    r"[^\x09\x0A\x0D\x20-\uD7FF\uE000-\uFFFD\U00010000-\U0010FFFF]"
)


def _strip_illegal_xml(value: object) -> object:
    if isinstance(value, str):
        return _ILLEGAL_XML_CHARS.sub("", value)
    return value


NonEmptyText = Annotated[
    str,
    BeforeValidator(_strip_illegal_xml),
    Field(min_length=1),
]
PlainText = Annotated[str, BeforeValidator(_strip_illegal_xml)]


class StrictModel(BaseModel):
    """Refuse les clés inconnues, les conversions de type et les espaces superflus."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        str_strip_whitespace=True,
    )


class Source(StrictModel):
    """Source proposée, à vérifier par l'utilisateur."""

    title: NonEmptyText = Field(alias="titre")
    url: PlainText
    comment: NonEmptyText = Field(alias="commentaire")


class Section(StrictModel):
    """Une partie du développement."""

    title: NonEmptyText = Field(alias="titre")
    paragraphs: list[NonEmptyText] = Field(alias="paragraphes", min_length=1)
    bullets: list[NonEmptyText] = Field(alias="puces", max_length=8)
    notes: list[NonEmptyText] = Field(alias="notes", min_length=1, max_length=3)
    illustration: PlainText = Field(default="", alias="illustration", max_length=400)


class Expose(StrictModel):
    """Exposé complet, prêt à être mis en page."""

    title: NonEmptyText = Field(alias="titre")
    subtitle: NonEmptyText = Field(alias="sous_titre")
    introduction: list[NonEmptyText] = Field(min_length=1)
    introduction_notes: list[NonEmptyText] = Field(
        alias="notes_introduction",
        min_length=1,
        max_length=3,
    )
    sections: list[Section] = Field(min_length=1, max_length=8)
    conclusion: list[NonEmptyText] = Field(min_length=1)
    conclusion_notes: list[NonEmptyText] = Field(
        alias="notes_conclusion",
        min_length=1,
        max_length=3,
    )
    audience_questions: list[NonEmptyText] = Field(
        alias="questions_public",
        min_length=3,
        max_length=3,
    )
    sources: list[Source] = Field(min_length=1)
