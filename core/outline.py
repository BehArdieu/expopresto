"""Lecture d'un plan saisi par l'utilisateur."""

from dataclasses import dataclass

from core.schemas import Expose

MAX_PARTS = 8
MAX_SUBPOINTS = 8


class OutlineError(ValueError):
    """Le plan saisi ne peut pas être utilisé."""


@dataclass(frozen=True)
class OutlinePart:
    """Une partie imposée, avec ses sous-parties éventuelles."""

    title: str
    subpoints: tuple[str, ...] = ()


def parse_outline(raw: str) -> tuple[OutlinePart, ...]:
    """Lit un plan : un titre par ligne, une sous-partie commence par un tiret."""
    if not raw or not raw.strip():
        return ()
    parts: list[OutlinePart] = []
    title: str | None = None
    subpoints: list[str] = []

    def flush() -> None:
        nonlocal title, subpoints
        if title:
            parts.append(OutlinePart(title, tuple(subpoints)))
        title = None
        subpoints = []

    for raw_line in raw.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line[0] in "-•*–":
            subpoint = line[1:].strip()
            if not subpoint:
                continue
            if title is None:
                raise OutlineError(
                    "Une sous-partie doit être écrite sous un titre de partie. "
                    "Commencez par le titre, puis les tirets."
                )
            if len(subpoints) >= MAX_SUBPOINTS:
                raise OutlineError(
                    f"{MAX_SUBPOINTS} sous-parties maximum pour « {title} »."
                )
            subpoints.append(subpoint)
            continue
        flush()
        title = line
        subpoints = []
    flush()
    if not parts:
        raise OutlineError("Le plan imposé ne contient aucun titre.")
    if len(parts) > MAX_PARTS:
        raise OutlineError(f"{MAX_PARTS} parties maximum dans le plan imposé.")
    return tuple(parts)


def apply_outline(expose: Expose, outline: tuple[OutlinePart, ...]) -> Expose:
    """Remplace les titres générés par ceux du plan imposé."""
    if not outline:
        return expose
    if len(expose.sections) != len(outline):
        raise OutlineError(
            f"Le plan imposé compte {len(outline)} parties, "
            f"la réponse en contient {len(expose.sections)}. "
            "Aucun fichier n'a été créé. Relancez la génération."
        )
    sections = [
        section.model_copy(update={"title": part.title})
        for section, part in zip(expose.sections, outline, strict=True)
    ]
    return expose.model_copy(update={"sections": sections})
