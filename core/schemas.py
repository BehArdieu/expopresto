"""Modèles Pydantic du JSON renvoyé par l'IA."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

NonEmptyText = Annotated[str, Field(min_length=1)]


class StrictModel(BaseModel):
    """Refuse les clés inconnues et ignore les espaces superflus."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Source(StrictModel):
    """Source proposée, à vérifier par l'utilisateur."""

    title: NonEmptyText = Field(alias="titre")
    url: str = ""
    comment: NonEmptyText = Field(alias="commentaire")


class Section(StrictModel):
    """Une partie du développement."""

    title: NonEmptyText = Field(alias="titre")
    paragraphs: list[NonEmptyText] = Field(alias="paragraphes", min_length=1)
    bullets: list[NonEmptyText] = Field(alias="puces")


class Expose(StrictModel):
    """Exposé complet, prêt à être mis en page."""

    title: NonEmptyText = Field(alias="titre")
    subtitle: NonEmptyText = Field(alias="sous_titre")
    introduction: list[NonEmptyText] = Field(min_length=1)
    sections: list[Section] = Field(min_length=1)
    conclusion: list[NonEmptyText] = Field(min_length=1)
    sources: list[Source] = Field(min_length=1)
